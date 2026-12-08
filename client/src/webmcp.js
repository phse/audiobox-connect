// WebMCP tools: lets an AI agent control the app (search, play, pause …).
//
// Three ways in:
//  1. navigator.modelContext (WebMCP browser API) - when the browser offers it
//  2. postMessage bridge for an embedding page - e.g. a home dashboard opens
//     the app in an iframe and its voice assistant calls the same tools:
//       child -> parent  { webmcp: 'werkzeuge', werkzeuge: [{ name, description, inputSchema }] }
//       parent -> child  { webmcp: 'liste' }                     (re-send the list)
//       parent -> child  { webmcp: 'aufruf', id, name, argumente }
//       child -> parent  { webmcp: 'ergebnis', id, ergebnis } | { webmcp: 'ergebnis', id, fehler }
//
// Only parents from ALLOWED_PARENTS may call tools, comma-separated: the
// <meta name="webmcp-parents"> tag, filled at build time from VUE_APP_WEBMCP_PARENTS
// (WEBMCP_PARENTS in deploy/.env) or by the backend at runtime (WEBMCP_PARENTS of
// the Docker container).

import {
  fetchAudiobooks, fetchAudiobookDetail, fetchCreativeTonies, fetchTonieHistory, fetchNextEpisode,
} from './api';
import uploadState, { startUpload } from './store/uploadStore';
import playerState, {
  playAlbum, togglePlayPause, playNext, playPrevious, stopPlayback, setVolume, playTrackAt,
} from './store/playerStore';

const parentsMeta = document.querySelector('meta[name="webmcp-parents"]');
const parentsSetting = (parentsMeta && parentsMeta.content) || process.env.VUE_APP_WEBMCP_PARENTS;
const ALLOWED_PARENTS = (parentsSetting || '')
  .split(',')
  .map((origin) => origin.trim())
  .filter(Boolean);

// Lowercase, umlauts folded, punctuation dropped - "Biene Maja" matches "Die Biene Maja".
function normalize(text) {
  return String(text || '')
    .toLowerCase()
    .replace(/ä/g, 'ae').replace(/ö/g, 'oe')
    .replace(/ü/g, 'ue')
    .replace(/ß/g, 'ss')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

function byEpisodeThenTitle(a, b) {
  if (a.episode_number === null && b.episode_number === null) return a.title.localeCompare(b.title);
  if (a.episode_number === null) return 1;
  if (b.episode_number === null) return -1;
  return a.episode_number - b.episode_number;
}

const summary = (book) => ({
  id: book.id,
  titel: book.title,
  serie: book.collection,
  folge: book.episode_number,
  gehoert: book.listened,
});

let booksCache = null;
async function books() {
  if (!booksCache) {
    booksCache = await fetchAudiobooks();
    setTimeout(() => { booksCache = null; }, 5 * 60 * 1000);
  }
  return booksCache;
}

function matches(book, query) {
  const q = normalize(query);
  return !q || normalize(book.collection).includes(q) || normalize(book.title).includes(q);
}

/** Resolve id / serie / titel / folge / ungehoert to one audiobook. */
async function findBook({
  id, serie, titel, folge, ungehoert,
}) {
  const all = await books();
  if (id) return all.find((b) => b.id === id) || null;

  let candidates = all.filter((b) => !b.hidden && !b.collection_hidden);
  if (serie) {
    const q = normalize(serie);
    const exact = candidates.filter((b) => normalize(b.collection) === q);
    candidates = exact.length
      ? exact
      : candidates.filter((b) => normalize(b.collection).includes(q));
  }
  if (titel) candidates = candidates.filter((b) => normalize(b.title).includes(normalize(titel)));
  candidates.sort(byEpisodeThenTitle);
  if (!candidates.length) return null;

  if (folge) {
    const n = Number(folge);
    // Real episode number first, otherwise position in the sorted series.
    return candidates.find((b) => b.episode_number === n) || candidates[n - 1] || null;
  }
  if (ungehoert) return candidates.find((b) => !b.listened) || null;
  return candidates[0];
}

/** Creative tonie by (part of) its name; the only one if there is just one. */
async function findTonie(name) {
  const tonies = await fetchCreativeTonies();
  if (!name) return tonies.length === 1 ? tonies[0] : null;
  const q = normalize(name);
  return tonies.find((t) => normalize(t.name) === q)
    || tonies.find((t) => normalize(t.name).includes(q))
    || null;
}

const tonieNames = async () => (await fetchCreativeTonies()).map((t) => t.name);

// Uploads take minutes - queue them on the server and report back right away;
// the app shows progress.
function beginUpload(book, tonie, options) {
  const waiting = uploadState.jobs.length;
  startUpload(book, tonie, options);
  return {
    gestartet: true,
    hoerspiel: book.title,
    tonie: tonie.name,
    hinweis: waiting
      ? `Steht an Stelle ${waiting + 1} der Warteschlange und läuft auf dem Server, auch wenn die App geschlossen wird.`
      : 'Das Aufspielen dauert einige Minuten und läuft auf dem Server, auch wenn die App geschlossen wird.',
  };
}

const tools = [
  {
    name: 'hoerspiele_suchen',
    description: 'Sucht Hörspiele in der Sammlung nach Serie (Künstler, z. B. "Biene Maja") oder Titel. Ohne Suchbegriff: alle Serien.',
    inputSchema: {
      type: 'object',
      properties: { suche: { type: 'string', description: 'Serie oder Titel, leer = Liste der Serien' } },
    },
    async execute({ suche } = {}) {
      const all = (await books()).filter((b) => !b.hidden && !b.collection_hidden);
      if (!suche) return { serien: [...new Set(all.map((b) => b.collection))].sort() };
      const found = all.filter((b) => matches(b, suche)).sort(byEpisodeThenTitle);
      return { anzahl: found.length, hoerspiele: found.slice(0, 25).map(summary) };
    },
  },
  {
    name: 'hoerspiel_abspielen',
    description: 'Spielt ein Hörspiel ab. Entweder per id (aus hoerspiele_suchen) oder per Serie + Folge (Folgennummer, 1 = erste Folge) bzw. Titel. ungehoert=true spielt die erste noch nicht gehörte Folge der Serie.',
    inputSchema: {
      type: 'object',
      properties: {
        id: { type: 'string' },
        serie: { type: 'string', description: 'z. B. "Biene Maja"' },
        folge: { type: 'integer', description: 'Folgennummer, 1 = erste' },
        titel: { type: 'string', description: 'Teil des Titels' },
        ungehoert: { type: 'boolean' },
      },
    },
    async execute(args = {}) {
      const book = await findBook(args);
      if (!book) return { fehler: 'Kein passendes Hörspiel gefunden' };
      const detail = await fetchAudiobookDetail(book.id);
      playAlbum(book, detail.tracks);
      return { spielt: summary(book) };
    },
  },
  {
    name: 'wiedergabe_steuern',
    description: 'Steuert die laufende Wiedergabe: pause, fortsetzen, stopp, naechster (Titel), vorheriger, titel (zu Titel Nummer springen, 1 = erster) oder lautstaerke (0-100) setzen.',
    inputSchema: {
      type: 'object',
      properties: {
        aktion: { type: 'string', enum: ['pause', 'fortsetzen', 'stopp', 'naechster', 'vorheriger', 'titel', 'lautstaerke'] },
        lautstaerke: { type: 'integer', description: '0-100, nur bei aktion=lautstaerke' },
        nummer: { type: 'integer', description: 'Titelnummer (1 = erster), nur bei aktion=titel' },
      },
      required: ['aktion'],
    },
    async execute({ aktion, lautstaerke, nummer } = {}) {
      if (!playerState.audiobookId && aktion !== 'lautstaerke') return { fehler: 'Gerade läuft nichts' };
      if (aktion === 'pause' && playerState.isPlaying) togglePlayPause();
      if (aktion === 'fortsetzen' && !playerState.isPlaying) togglePlayPause();
      if (aktion === 'stopp') stopPlayback();
      if (aktion === 'naechster') playNext();
      if (aktion === 'vorheriger') playPrevious();
      if (aktion === 'lautstaerke') setVolume(Number(lautstaerke) / 100);
      if (aktion === 'titel') playTrackAt(Number(nummer) - 1);
      return { ok: true, aktion };
    },
  },
  {
    name: 'tonies_auflisten',
    description: 'Listet die Kreativ-Tonies mit freiem Platz und den Titeln, die gerade darauf sind.',
    inputSchema: { type: 'object', properties: {} },
    async execute() {
      const tonies = await fetchCreativeTonies();
      return {
        tonies: tonies.map((t) => ({
          name: t.name,
          freiMinuten: Math.floor(t.seconds_remaining / 60),
          titel: t.chapters.map((c) => c.title),
        })),
      };
    },
  },
  {
    name: 'auf_tonie_laden',
    description: 'Lädt ein Hörspiel auf einen Kreativ-Tonie. Hörspiel per id oder Serie + Folge/Titel/ungehoert wie bei hoerspiel_abspielen. modus "ersetzen" (Standard) löscht die bisherigen Titel, "anhaengen" hängt an.',
    inputSchema: {
      type: 'object',
      properties: {
        tonie: { type: 'string', description: 'Name des Kreativ-Tonies (Teil reicht)' },
        id: { type: 'string' },
        serie: { type: 'string' },
        folge: { type: 'integer', description: 'Folgennummer, 1 = erste' },
        titel: { type: 'string' },
        ungehoert: { type: 'boolean' },
        modus: { type: 'string', enum: ['ersetzen', 'anhaengen'] },
      },
      required: ['tonie'],
    },
    async execute({ tonie: tonieName, modus, ...criteria } = {}) {
      const tonie = await findTonie(tonieName);
      if (!tonie) return { fehler: 'Tonie nicht gefunden', tonies: await tonieNames() };
      const book = await findBook(criteria);
      if (!book) return { fehler: 'Kein passendes Hörspiel gefunden' };
      return beginUpload(book, tonie, { mode: modus === 'anhaengen' ? 'append' : 'replace' });
    },
  },
  {
    name: 'naechste_folge_aufspielen',
    description: 'Lädt die nächste Folge der Serie, die zuletzt auf den Tonie gespielt wurde, auf diesen Tonie (ersetzt die bisherigen Titel). nur_anzeigen=true nennt die Folge nur.',
    inputSchema: {
      type: 'object',
      properties: {
        tonie: { type: 'string', description: 'Name des Kreativ-Tonies (Teil reicht)' },
        nur_anzeigen: { type: 'boolean' },
      },
      required: ['tonie'],
    },
    async execute({ tonie: tonieName, nur_anzeigen: onlyShow } = {}) {
      const tonie = await findTonie(tonieName);
      if (!tonie) return { fehler: 'Tonie nicht gefunden', tonies: await tonieNames() };
      const { next, current, message } = await fetchNextEpisode(tonie.id);
      if (!next) return { fehler: message };
      if (onlyShow) return { bisher: current && summary(current), naechste: summary(next) };
      return beginUpload(next, tonie, { mode: 'replace' });
    },
  },
  {
    name: 'tonie_verlauf',
    description: 'Was wurde wann auf einen Kreativ-Tonie geladen (neueste zuerst)? Einträge lassen sich per auf_tonie_laden mit der id erneut aufspielen.',
    inputSchema: {
      type: 'object',
      properties: {
        tonie: { type: 'string', description: 'Name des Kreativ-Tonies (Teil reicht)' },
        anzahl: { type: 'integer', description: 'Standard 10' },
      },
      required: ['tonie'],
    },
    async execute({ tonie: tonieName, anzahl } = {}) {
      const tonie = await findTonie(tonieName);
      if (!tonie) return { fehler: 'Tonie nicht gefunden', tonies: await tonieNames() };
      const history = await fetchTonieHistory(tonie.id);
      return {
        tonie: tonie.name,
        verlauf: history.slice(0, anzahl || 10).map((e) => ({
          id: e.audiobook_id,
          titel: e.title,
          serie: e.collection,
          wann: e.at,
          angehaengt: e.mode === 'append',
          nochVorhanden: e.available,
        })),
      };
    },
  },
  {
    name: 'wiedergabe_status',
    description: 'Was läuft gerade (Hörspiel, Titel, spielt/pausiert)?',
    inputSchema: { type: 'object', properties: {} },
    async execute() {
      if (!playerState.audiobookId) return { spielt: false };
      const track = playerState.tracks[playerState.currentIndex] || {};
      return {
        spielt: playerState.isPlaying,
        hoerspiel: playerState.audiobookTitle,
        serie: playerState.collection,
        titel: track.title || null,
        titelNummer: playerState.currentIndex + 1,
        titelAnzahl: playerState.tracks.length,
        titelListe: playerState.tracks.map((t) => t.title),
        zeit: playerState.currentTime,
        dauer: playerState.duration,
        cover: playerState.coverUri,
      };
    },
  },
];

const descriptions = () => tools.map(({ name, description, inputSchema }) => ({
  name, description, inputSchema,
}));

function registerWithBrowser() {
  const context = navigator.modelContext;
  if (!context) return;
  try {
    if (typeof context.registerTool === 'function') {
      tools.forEach((tool) => context.registerTool({
        ...tool, execute: (args) => tool.execute(args),
      }));
    } else if (typeof context.provideContext === 'function') {
      context.provideContext({ tools });
    }
  } catch (e) {
    // eslint-disable-next-line no-console
    console.warn('[webmcp]', e.message);
  }
}

function startBridge() {
  if (window.parent === window) return; // not embedded
  const send = (message, origin) => window.parent.postMessage(message, origin);

  window.addEventListener('message', async (event) => {
    if (!ALLOWED_PARENTS.includes(event.origin)) return;
    const message = event.data || {};
    if (message.webmcp === 'liste') send({ webmcp: 'werkzeuge', werkzeuge: descriptions() }, event.origin);
    if (message.webmcp !== 'aufruf') return;
    const tool = tools.find((t) => t.name === message.name);
    try {
      if (!tool) throw new Error(`Unbekanntes Werkzeug ${message.name}`);
      const ergebnis = await tool.execute(message.argumente || {});
      send({ webmcp: 'ergebnis', id: message.id, ergebnis }, event.origin);
    } catch (e) {
      send({ webmcp: 'ergebnis', id: message.id, fehler: e.message }, event.origin);
    }
  });

  // Announce to every allowed parent - postMessage drops it for non-matching origins.
  ALLOWED_PARENTS.forEach((origin) => send({ webmcp: 'werkzeuge', werkzeuge: descriptions() }, origin));
}

// 3. window.webmcp for a dashboard's tablet app, which opens MyTonie in its own
//    window ("tab") and runs code in it - no parent frame, no postMessage.
function exposeOnWindow() {
  window.webmcp = {
    liste: descriptions,
    async aufrufen(name, argumente) {
      const tool = tools.find((t) => t.name === name);
      if (!tool) throw new Error(`Unbekanntes Werkzeug ${name}`);
      return tool.execute(argumente || {});
    },
  };
}

export default function startWebMcp() {
  registerWithBrowser();
  startBridge();
  exposeOnWindow();
}
