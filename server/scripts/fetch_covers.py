"""
Fetch cover art for audiobooks, preferring, in order:
  0. A cover.jpg/.jpeg/.png file placed directly in the audiobook's own
     folder - for a flat collection (group_kind="file") that "own folder"
     is really the shared collection folder, so this step is skipped there
     and search/download runs per episode instead (see AudioBook._build()).
  1. Audible (unofficial but widely-used public catalog API, no auth)
  2. Apple Music / iTunes Search API (no auth)
  3. YouTube video thumbnail (requires YOUTUBE_API_KEY env var)

Covers already embedded in a track's MP3 tags, or provided via a folder
cover file, are left untouched - this script only ever fills in or
replaces *downloaded* covers under assets/covers/, never files that
AudioBook.from_leaf_dir() would source from the audio file or folder
itself.

An audiobook is skipped entirely if a previously-downloaded cover already
sits under assets/covers/<id>.* - so re-running this script (e.g. on a
schedule) only ever does work for audiobooks that still lack a cover, not
the whole library. Pass --force to ignore that and refresh every cover.

Run from the server/ directory with the venv activated:
    set -a; source ../.env; set +a
    python scripts/fetch_covers.py
"""
import argparse
import imghdr
import json
import logging
import os
import re
import sys
import time
from io import BytesIO
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import localstorage.client  # noqa: E402
from models.audio import AudioBook  # noqa: E402
from tinytag import TinyTag  # noqa: E402

logging.basicConfig(level=logging.INFO, stream=sys.stderr)
logger = logging.getLogger(__name__)

AUDIOBOOKS_ROOT = Path("assets/audiobooks")
COVERS_DIR = Path("assets/covers")
OVERRIDES_FILE = Path("data/overrides.json")


def protected_cover_ids():
    """
    Ids whose cover was set via the web UI's "Cover hinzufügen/tauschen" or
    "Cover erneut suchen" (see app.py's _protected_cover_ids()) - must be
    passed into AudioBook.from_leaf_dir() here too, since it independently
    triggers the same discovery/persist_cover() codepath as app.py and would
    otherwise silently overwrite a manually-set cover on every run.
    """
    if not OVERRIDES_FILE.exists():
        return frozenset()
    overrides = json.loads(OVERRIDES_FILE.read_text())
    return frozenset(entity_id for entity_id, override in overrides.items() if override.get("manual_cover"))


YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")
FOLDER_COVER_FILENAMES = {"cover.jpg", "cover.jpeg", "cover.png"}
NO_ARTIST_MARKER = ".noartist"

REQUEST_DELAY_SECONDS = 1.0

EPISODE_MARKER_RE = re.compile(r"\(S\d+[/_]\d+\)\s*$")
LEADING_CODE_RE = re.compile(r"^\s*\d{1,4}\s*[-/]\s*")
TRAILING_TEIL_RE = re.compile(r"\s*[\(\[]?\s*(teil|part)\s*\d+\s*[\)\]]?\s*$", re.IGNORECASE)
WORD_RE = re.compile(r"[a-zäöüß0-9]+")

# Fraction of the episode title's significant words that must show up in a
# search result's own title before it's trusted - protects against a source
# returning an unrelated-but-similarly-named product (e.g. Audible matching
# "Kommt und singt mit Pittiplatsch" to a completely different, unrelated
# "... Neue Abenteuer mit Pittiplatsch"). Calibrated against real mismatches:
# a wrong-episode/wrong-product match scores ~0.0-0.33, a correct one 1.0.
TITLE_MATCH_THRESHOLD = 0.4
STOPWORDS = {"der", "die", "das", "und", "mit", "von", "im", "am", "zum", "zur", "ein", "eine", "des", "den", "dem"}

youtube_quota_exhausted = False


def clean_search_title(title: str) -> str:
    # Some rips carry a YouTube-style "Real Title | Monthly Promo Label"
    # title; the part before the pipe is the actual episode title.
    t = title.split("|", 1)[0]
    t = EPISODE_MARKER_RE.sub("", t)
    t = TRAILING_TEIL_RE.sub("", t)
    t = LEADING_CODE_RE.sub("", t)
    return t.strip(" :-")


def _significant_words(text: str) -> set:
    return {w for w in WORD_RE.findall(text.lower()) if w not in STOPWORDS and len(w) > 1}


def title_matches(reference_title: str, candidate_title: str) -> bool:
    """
    Whether a search result's own title is close enough to `reference_title`
    (the episode title alone, deliberately without any collection/series
    prefix so a wrong episode within the right series doesn't inflate the
    score - see TITLE_MATCH_THRESHOLD) to trust its cover art.
    """
    reference_words = _significant_words(reference_title)
    candidate_words = _significant_words(candidate_title)
    if not reference_words or not candidate_words:
        return False
    overlap = len(reference_words & candidate_words) / len(reference_words)
    return overlap >= TITLE_MATCH_THRESHOLD


def build_query(book) -> str:
    """
    Search query for a cover lookup. Normally prefixed with the collection
    name, since for a real series/franchise that's helpful disambiguating
    context (e.g. "Bibi Blocksberg"). But some collections are just a
    personal grouping of otherwise unrelated titles (e.g. "Geschenke von Oma") - the
    collection name there is noise that can cause wrong matches. Placing a
    `.noartist` marker file directly in such a collection's folder (same
    idea as the `.notonie` exclusion marker in localstorage/client.py) opts
    it out of that prefix.
    """
    title = clean_search_title(book.album)
    collection_dir = AUDIOBOOKS_ROOT / book.collection
    if (collection_dir / NO_ARTIST_MARKER).exists():
        return title
    return f"{book.collection} {title}"


def has_folder_cover(leaf_dir: Path) -> bool:
    return any(f.is_file() and f.name.lower() in FOLDER_COVER_FILENAMES for f in leaf_dir.iterdir())


def has_downloaded_cover(album_id: str) -> bool:
    return any(COVERS_DIR.glob(f"{album_id}.*"))


def has_embedded_cover(first_track_file: Path) -> bool:
    try:
        image = TinyTag.get(str(first_track_file), image=True).get_image()
    except Exception as e:
        logger.warning("Could not check embedded cover for %s: %s", first_track_file, e)
        return False

    if not image:
        return False

    # Mirror AudioBook.persist_cover(): bytes with an unrecognizable image
    # format are as good as no cover at all.
    return imghdr.what(BytesIO(image)) is not None


def search_audible(query: str, reference_title: str) -> "str | None":
    try:
        resp = requests.get(
            "https://api.audible.de/1.0/catalog/products",
            params={"keywords": query, "num_results": 1, "response_groups": "media,product_desc"},
            timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.warning("Audible search failed for %r: %s", query, e)
        return None

    products = resp.json().get("products", [])
    if not products:
        return None

    product = products[0]
    if not title_matches(reference_title, product.get("title") or ""):
        logger.info("Ignoring low-confidence Audible match for %r: %r", query, product.get("title"))
        return None

    images = product.get("product_images", {})
    if not images:
        return None

    best_size = max(images, key=lambda size: int(size))
    return images[best_size]


def search_itunes(query: str, reference_title: str) -> "str | None":
    for media in ("audiobook", "music"):
        try:
            resp = requests.get(
                "https://itunes.apple.com/search",
                params={"term": query, "country": "de", "media": media, "limit": 3},
                timeout=10,
            )
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.warning("iTunes search failed for %r (%s): %s", query, media, e)
            continue

        for result in resp.json().get("results", []):
            candidate_title = result.get("collectionName") or result.get("trackName") or ""
            if not title_matches(reference_title, candidate_title):
                continue
            artwork = result.get("artworkUrl100")
            if artwork:
                return artwork.replace("100x100bb", "600x600bb")

        logger.info("No sufficiently close iTunes (%s) match for %r", media, query)

    return None


def search_youtube(query: str, reference_title: str) -> "str | None":
    global youtube_quota_exhausted  # noqa: PLW0603
    if not YOUTUBE_API_KEY or youtube_quota_exhausted:
        return None

    try:
        resp = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={
                "part": "snippet",
                "type": "video",
                "maxResults": 1,
                "q": f"{query} Hörspiel",
                "key": YOUTUBE_API_KEY,
            },
            timeout=10,
        )
    except requests.RequestException as e:
        logger.warning("YouTube search failed for %r: %s", query, e)
        return None

    if resp.status_code == 403:
        logger.warning("YouTube quota exhausted, disabling YouTube fallback for the rest of this run")
        youtube_quota_exhausted = True
        return None

    if not resp.ok:
        logger.warning("YouTube search failed for %r: %s %s", query, resp.status_code, resp.text)
        return None

    items = resp.json().get("items", [])
    if not items:
        return None

    candidate_title = items[0]["snippet"].get("title") or ""
    if not title_matches(reference_title, candidate_title):
        logger.info("Ignoring low-confidence YouTube match for %r: %r", query, candidate_title)
        return None

    return items[0]["snippet"]["thumbnails"]["high"]["url"]


def download_cover(url: str, album_id: str) -> "Path | None":
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.warning("Downloading cover from %s failed: %s", url, e)
        return None

    ext = ".png" if "png" in resp.headers.get("Content-Type", "") else ".jpg"
    for old in COVERS_DIR.glob(f"{album_id}.*"):
        old.unlink()
    out_path = COVERS_DIR / f"{album_id}{ext}"
    out_path.write_bytes(resp.content)
    return out_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--force",
        action="store_true",
        help="Also refresh audiobooks that already have a previously-downloaded cover.",
    )
    args = parser.parse_args()

    COVERS_DIR.mkdir(parents=True, exist_ok=True)

    leaf_dirs = localstorage.client.audiobooks(AUDIOBOOKS_ROOT)
    protected_ids = protected_cover_ids()
    books = [book for leaf in leaf_dirs for book in AudioBook.from_leaf_dir(leaf, AUDIOBOOKS_ROOT, protected_ids)]
    logger.info("Discovered %d audiobooks", len(books))

    stats = {
        "folder": 0,
        "embedded": 0,
        "already_downloaded": 0,
        "audible": 0,
        "itunes": 0,
        "youtube": 0,
        "no_match": 0,
    }
    no_match = []

    for book in books:
        if not book.tracks:
            continue

        if book.id in protected_ids:
            # User explicitly chose this cover via "Cover hinzufügen/tauschen"
            # or "Cover erneut suchen" in the web UI - --force is about
            # ignoring the "already downloaded" skip below, not about
            # overriding a deliberate manual choice.
            stats["already_downloaded"] += 1
            continue

        # For a flat collection (group_kind="file") the "folder" is the
        # shared collection folder - its cover.jpg belongs to the collection,
        # not to this one episode (see AudioBook._build()), so it must not
        # count as this episode already having a cover.
        if book.group_kind != "file" and has_folder_cover(book.tracks[0].file.parent):
            stats["folder"] += 1
            continue

        if has_embedded_cover(book.tracks[0].file):
            stats["embedded"] += 1
            continue

        if not args.force and has_downloaded_cover(book.id):
            stats["already_downloaded"] += 1
            continue

        query = build_query(book)
        reference_title = clean_search_title(book.album)
        logger.info("Resolving cover for %r", query)

        url = search_audible(query, reference_title)
        source = "audible"
        if not url:
            time.sleep(REQUEST_DELAY_SECONDS)
            url = search_itunes(query, reference_title)
            source = "itunes"
        if not url:
            time.sleep(REQUEST_DELAY_SECONDS)
            url = search_youtube(query, reference_title)
            source = "youtube"

        if not url:
            logger.warning("No cover found anywhere for %r", query)
            stats["no_match"] += 1
            no_match.append(query)
            time.sleep(REQUEST_DELAY_SECONDS)
            continue

        saved = download_cover(url, book.id)
        if saved:
            logger.info("Saved %s cover to %s", source, saved)
            stats[source] += 1
        else:
            stats["no_match"] += 1
            no_match.append(query)

        time.sleep(REQUEST_DELAY_SECONDS)

    logger.info("Done. %s", stats)
    if no_match:
        logger.info("No match for:\n%s", "\n".join(no_match))


if __name__ == "__main__":
    main()
