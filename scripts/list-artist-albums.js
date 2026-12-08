#!/usr/bin/env node
/**
 * List all Hörspiel (audio-drama) albums for an Apple Music artist, grouped
 * by sub-series - the parenthetical suffix in the album title, e.g.
 * "(Das Original-Hörspiel zur TV-Serie)" vs "(Das Original-Hörspiel zum
 * Kinofilm)" - and sorted by episode number within each group, instead of
 * Apple's own reverse-chronological order on the artist page.
 *
 * Uses the public, unauthenticated iTunes Lookup API (the same one
 * server/scripts/fetch_covers.py already relies on for cover search) rather
 * than scraping music.apple.com itself: that page's "full-albums" tab loads
 * more than its first 20 items via Apple's internal web-app API, which
 * needs a bearer token minted at runtime for the web player's JS bundle and
 * isn't meant for outside use. The Lookup API returns every album in one
 * request and needs no auth at all.
 *
 * Usage:
 *   node scripts/list-artist-albums.mjs <apple-music-artist-url-or-id> [options]
 *
 * Options:
 *   --country <cc>   iTunes storefront, default "de"
 *   --all            include every album, not just genre "Hörspiele" -
 *                     e.g. also plain music releases from the same artist
 *   --json           print machine-readable JSON instead of the grouped
 *                     text listing
 *   --urls-only      print just the album URLs, one per line, in the same
 *                     grouped/sorted order - no titles or headers, e.g. for
 *                     piping straight into another tool
 *
 * Examples:
 *   node scripts/list-artist-albums.mjs \
 *     https://music.apple.com/de/artist/dora/1827912226/full-albums
 *   node scripts/list-artist-albums.mjs 553475434 --json > mia-and-me.json
 *   node scripts/list-artist-albums.mjs 553475434 --urls-only | xargs ...
 */

const ARTIST_ID_RE = /\/artist\/[^/]+\/(\d+)/;
// Titles look like "Folge 12: Der Titel (Das Original-Hörspiel zur TV-Serie)",
// occasionally with a trailing Apple release-type suffix like "- EP".
const GROUP_RE = /\(([^()]+)\)\s*(?:-\s*EP)?\s*$/;
const NUMBER_RE = /^folge\s*0*(\d+)/i;
const NO_GROUP_LABEL = "Ohne erkennbare Serie";

function parseArgs(argv) {
  const args = {
    country: "de", all: false, json: false, urlsOnly: false, input: null,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--country") {
      i += 1;
      args.country = argv[i];
    } else if (arg === "--all") {
      args.all = true;
    } else if (arg === "--json") {
      args.json = true;
    } else if (arg === "--urls-only") {
      args.urlsOnly = true;
    } else if (!arg.startsWith("--")) {
      args.input = arg;
    } else {
      throw new Error(`Unbekannte Option: ${arg}`);
    }
  }
  if (!args.input) {
    throw new Error("Bitte einen Apple-Music-Artist-Link oder eine Artist-ID angeben.");
  }
  return args;
}

function extractArtistId(input) {
  if (/^\d+$/.test(input)) return input;
  const match = ARTIST_ID_RE.exec(input);
  if (!match) throw new Error(`Konnte keine Artist-ID aus "${input}" lesen.`);
  return match[1];
}

async function fetchArtistCatalog(artistId, country) {
  const url = `https://itunes.apple.com/lookup?id=${artistId}&entity=album&limit=200&country=${country}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`iTunes-Lookup fehlgeschlagen: ${res.status} ${res.statusText}`);
  const data = await res.json();
  if (data.resultCount === 0) throw new Error("Keine Ergebnisse - ist die Artist-ID/der Link korrekt?");
  return data.results;
}

// Some releases have tiny formatting drift in the series suffix (e.g. "Das
// Original-Hörspiel zur TV-Serie" vs "Das Original Hörspiel zur TV-Serie",
// missing the hyphen) - normalize whitespace/hyphens for the grouping key so
// those don't fracture into confusing near-duplicate groups, while the
// original text is still what's shown as the group's label.
function normalizeGroupKey(label) {
  return label.toLowerCase().replace(/[\s-]+/g, " ").trim();
}

function groupAlbums(albums) {
  const groups = new Map();
  for (const album of albums) {
    const title = album.collectionName;
    const groupMatch = GROUP_RE.exec(title);
    const label = groupMatch ? groupMatch[1].trim() : NO_GROUP_LABEL;
    const key = normalizeGroupKey(label);
    const numberMatch = NUMBER_RE.exec(title);
    const number = numberMatch ? parseInt(numberMatch[1], 10) : null;

    if (!groups.has(key)) groups.set(key, { label, items: [] });
    groups.get(key).items.push({
      number,
      title,
      // Apple's API tacks an affiliate/tracking "?uo=4" query param onto
      // every collectionViewUrl - the numeric album id in the path is
      // already all that's needed, so drop it for a clean link.
      url: album.collectionViewUrl.split("?")[0],
      releaseDate: album.releaseDate ? album.releaseDate.slice(0, 10) : null,
      trackCount: album.trackCount ?? null,
    });
  }
  return [...groups.values()];
}

function firstNumber(items) {
  return items.find((item) => item.number !== null)?.number;
}

function sortGroups(groups) {
  for (const group of groups) {
    group.items.sort((a, b) => {
      if (a.number === null && b.number === null) return a.title.localeCompare(b.title, "de");
      if (a.number === null) return 1;
      if (b.number === null) return -1;
      return a.number - b.number;
    });
  }
  groups.sort((a, b) => {
    const aNum = firstNumber(a.items);
    const bNum = firstNumber(b.items);
    if (aNum === undefined && bNum === undefined) return a.label.localeCompare(b.label, "de");
    if (aNum === undefined) return 1;
    if (bNum === undefined) return -1;
    if (aNum !== bNum) return aNum - bNum;
    return a.label.localeCompare(b.label, "de");
  });
  return groups;
}

function printUrlsOnly(groups) {
  for (const group of groups) {
    for (const item of group.items) {
      console.log(item.url);
    }
  }
}

function printText(artistName, groups, totalCount, keptCount) {
  console.log(`${artistName} - ${keptCount} von ${totalCount} Alben\n`);
  for (const group of groups) {
    console.log(`## ${group.label} (${group.items.length})`);
    for (const item of group.items) {
      const num = item.number !== null ? String(item.number).padStart(2, "0") : "  ";
      console.log(`  ${num}  ${item.title}`);
      console.log(`      ${item.url}`);
    }
    console.log("");
  }
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const artistId = extractArtistId(args.input);
  const results = await fetchArtistCatalog(artistId, args.country);

  const artistEntry = results.find((r) => r.wrapperType === "artist");
  const artistName = artistEntry ? artistEntry.artistName : `Artist ${artistId}`;

  let albums = results.filter((r) => r.wrapperType === "collection");
  const totalCount = albums.length;
  if (!args.all) {
    albums = albums.filter((a) => a.primaryGenreName === "Hörspiele");
  }

  const groups = sortGroups(groupAlbums(albums));

  if (args.urlsOnly) {
    printUrlsOnly(groups);
  } else if (args.json) {
    console.log(JSON.stringify({
      artistName, artistId, totalAlbums: totalCount, listedAlbums: albums.length, groups,
    }, null, 2));
  } else {
    printText(artistName, groups, totalCount, albums.length);
  }
}

main().catch((err) => {
  console.error(`Fehler: ${err.message}`);
  process.exitCode = 1;
});
