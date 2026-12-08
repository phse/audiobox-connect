import json
import logging
import mimetypes
import os
import sys
import uuid
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from flask import Flask, Response, jsonify, request, send_file, send_from_directory
from flask_cors import CORS
from tinytag import TinyTag

import frontend_config
import localstorage.client
import loudness
import track_units
import upload_jobs

# configuration
from i18n import request_lang, t
from models.audio import AudioBook, sanitize_filename
from models.tonie import Tonie
from scripts.fetch_covers import (
    NO_ARTIST_MARKER,
    build_query,
    clean_search_title,
    download_cover,
    search_audible,
    search_itunes,
    search_youtube,
)
from tagging import UnsupportedTagFormat, write_tag
from toniecloud.client import TonieCloud, UploadError
from toniecloud.graphql_client import GraphQLError, TonieCloudGraphQLReader

logging.basicConfig(level=logging.DEBUG, stream=sys.stderr)
logger = logging.getLogger(__name__)

DEBUG = True
AUDIOBOOKS_ROOT = Path("assets/audiobooks")
COVERS_ROOT = Path("assets/covers")
FRONTEND_DIST = Path("client_dist")
LISTENED_FILE = Path("data/listened.json")
OVERRIDES_FILE = Path("data/overrides.json")
HISTORY_FILE = Path("data/history.json")
HISTORY_LIMIT = 1000

# The system mimetypes database used by mimetypes.guess_type() is
# platform-dependent (e.g. it knows ".m4a" on macOS but not on the NAS's
# Linux/Python install, and even where it does, "*.m4a" guesses
# "audio/mp4a-latm", which browsers don't recognize as a playable <audio>
# source) - so audiobook file extensions are mapped explicitly here instead
# of relying on guess_type() to get them right.
AUDIO_MIMETYPES = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".m4b": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
}



def load_listened():
    if LISTENED_FILE.exists():
        return set(json.loads(LISTENED_FILE.read_text()))
    return set()


def save_listened():
    LISTENED_FILE.parent.mkdir(parents=True, exist_ok=True)
    LISTENED_FILE.write_text(json.dumps(sorted(listened_ids)))


def load_overrides():
    if OVERRIDES_FILE.exists():
        return json.loads(OVERRIDES_FILE.read_text())
    return {}


def save_overrides():
    OVERRIDES_FILE.parent.mkdir(parents=True, exist_ok=True)
    OVERRIDES_FILE.write_text(json.dumps(overrides))


def load_history():
    if HISTORY_FILE.exists():
        return json.loads(HISTORY_FILE.read_text())
    return []


def save_history():
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(history[-HISTORY_LIMIT:], ensure_ascii=False))


listened_ids = load_listened()
overrides = load_overrides()
# Chronological log of what was put on which creative tonie (oldest first) -
# lets the app show a per-tonie history, re-upload an earlier entry and find
# "the next episode" of whatever was put on a tonie last.
history = load_history()

# instantiate the app
app = Flask(__name__)
app.config.from_object(__name__)

# enable CORS
CORS(app, resources={r"/*": {"origins": "*"}})

tonie_cloud_api = TonieCloud(os.environ.get("TONIE_AUDIO_MATCH_USER"), os.environ.get("TONIE_AUDIO_MATCH_PASS"))
creative_tonies = tonie_cloud_api.creativetonies()

# GraphQL is the default for all reads (households/tonieboxes/creative
# tonies/content tonies) - one request fetches the whole household tree
# instead of one REST call per household/box/tonie. All writes (upload,
# chapter management, renames) still go through tonie_cloud_api above no
# matter what - tonies.de's public GraphQL endpoint exposes no mutations at
# all, only queries. Set TONIE_CLOUD_READER=rest to fall back to the REST
# reader instantly if GraphQL ever turns out to be missing something REST has
# (it already lacks a toniebox's onlineState, see TonieCloudGraphQLReader).
if os.environ.get("TONIE_CLOUD_READER", "graphql").lower() == "rest":
    tonie_cloud_reader = tonie_cloud_api
else:
    tonie_cloud_reader = TonieCloudGraphQLReader(
        os.environ.get("TONIE_AUDIO_MATCH_USER"), os.environ.get("TONIE_AUDIO_MATCH_PASS")
    )


def _protected_cover_ids():
    """
    Ids (audiobook or `collection::<name>` hashes) whose cover was set via
    "Cover hinzufügen/tauschen" or "Cover erneut suchen" - AudioBook._build()
    must never let a folder/embedded cover silently overwrite these on a
    rescan/restart (see the protected_ids param it threads through from
    AudioBook.from_leaf_dir()).
    """
    return frozenset(entity_id for entity_id, override in overrides.items() if override.get("manual_cover"))


def discover_audiobooks():
    leaf_dirs = localstorage.client.audiobooks(AUDIOBOOKS_ROOT)
    logger.debug("Discovered %d leaf folder(s) under %s", len(leaf_dirs), AUDIOBOOKS_ROOT)
    protected_ids = _protected_cover_ids()
    for leaf_dir in leaf_dirs:
        for audiobook in AudioBook.from_leaf_dir(leaf_dir, AUDIOBOOKS_ROOT, protected_ids):
            yield audiobook


def sorted_tracks(audiobook: AudioBook):
    # Track indexes everywhere (detail, preview, upload jobs, history) are positions in this order.
    return track_units.sort_tracks(audiobook.tracks)


def _versioned_cover_uri(cover_path: Path) -> str:
    """
    Cover filenames are content-independent hashes that get reused in place
    (rename/upload/delete/fetch all write to the same <id>.* path) - append
    the file's actual mtime as a query param so the URL itself changes
    whenever the underlying image does. That way even a browser that already
    cached the old (pre-fix) long-lived response for the un-versioned URL
    fetches fresh content, instead of depending solely on it re-checking the
    Cache-Control header on the cover_asset route.
    """
    try:
        version = int(cover_path.stat().st_mtime)
    except OSError:
        version = 0
    return f"{cover_path.relative_to(AudioBook.covers)}?v={version}"


def _collection_covers():
    result = {}
    for collection in {album.collection for album in audio_books_models}:
        collection_id = _collection_id(collection)
        if overrides.get(collection_id, {}).get("manual_cover"):
            manual = AudioBook.existing_cover(AudioBook.cover_path_for(collection_id))
            if manual:
                result[collection] = _versioned_cover_uri(manual)
                continue
        cover = AudioBook.collection_cover_relative(AUDIOBOOKS_ROOT, collection)
        if cover:
            result[collection] = _versioned_cover_uri(AudioBook.covers / cover)
    return result


def _set_override_flag(entity_id: str, key: str, value: bool) -> None:
    entry = overrides.setdefault(entity_id, {})
    if value:
        entry[key] = True
    else:
        entry.pop(key, None)
        if not entry:
            overrides.pop(entity_id, None)
    save_overrides()


def _set_manual_cover(entity_id: str, manual: bool) -> None:
    _set_override_flag(entity_id, "manual_cover", manual)


def _collection_id(collection_name: str) -> str:
    return AudioBook.path_hash(f"collection::{collection_name}")


def _has_noartist_marker(collection: str) -> bool:
    # A `.noartist` marker means the collection is just a personal grouping
    # of otherwise unrelated titles (see build_query() in fetch_covers.py),
    # not a real series/franchise - so whatever albumartist tag its tracks
    # happen to carry (ripper name, "Various", ...) isn't meaningful and
    # shouldn't be shown as the audiobook's artist.
    return (AUDIOBOOKS_ROOT / collection / NO_ARTIST_MARKER).exists()


def _display_artist(book: AudioBook) -> Optional[str]:
    return None if _has_noartist_marker(book.collection) else book.artist


def _book_summary(book: AudioBook) -> dict:
    return {
        "id": book.id,
        "artist": _display_artist(book),
        "title": book.album,
        "disc": book.album_no,
        "collection": book.collection,
        "episode_number": book.episode_number,
        "track_count": len(book.tracks),
        "total_duration": sum(t.duration for t in book.tracks),
        "cover_uri": _versioned_cover_uri(book.cover) if book.cover else None,
        "collection_cover_uri": collection_covers.get(book.collection),
        "renamable": book.group_kind in ("album", "file"),
    }


COVERS_ROOT.mkdir(parents=True, exist_ok=True)

audio_books_models = list(discover_audiobooks())
audio_books_by_id = {album.id: album for album in audio_books_models}
collection_covers = _collection_covers()
audio_books = [_book_summary(album) for album in audio_books_models]


def _replace_book_in_models(old_id, new_book):
    for i, book in enumerate(audio_books_models):
        if book.id == old_id:
            audio_books_models[i] = new_book
            break
    else:
        audio_books_models.append(new_book)
    if old_id != new_book.id:
        audio_books_by_id.pop(old_id, None)
    audio_books_by_id[new_book.id] = new_book


def _replace_summary(old_id, new_book):
    global audio_books  # noqa: PLW0603
    audio_books = [s for s in audio_books if s["id"] != old_id] + [_book_summary(new_book)]


def _refresh_collection_covers():
    global collection_covers  # noqa: PLW0603
    collection_covers = _collection_covers()


def _refresh_summaries_for_collection(collection_name):
    for i, summary in enumerate(audio_books):
        if summary["collection"] == collection_name:
            audio_books[i] = _book_summary(audio_books_by_id[summary["id"]])


def migrate_book_state(old_id: str, new_book: AudioBook) -> AudioBook:
    """
    After a rename/move produces `new_book` (freshly re-discovered, with a new
    id derived from its new path and/or tag content), carry over everything
    that was keyed by the old id: a downloaded cover (unless the rescan
    already found a folder/embedded cover and the old id wasn't a manual
    override), the listened flag, and hidden/episode_number/manual_cover
    overrides.
    """
    new_id = new_book.id
    if old_id != new_id:
        old_covers = list(COVERS_ROOT.glob(f"{old_id}.*"))
        manual_cover = overrides.get(old_id, {}).get("manual_cover", False)
        if (new_book.cover is None or manual_cover) and old_covers:
            migrated = COVERS_ROOT / f"{new_id}{old_covers[0].suffix}"
            old_covers[0].rename(migrated)
            new_book = replace(new_book, cover=migrated)
            old_covers = old_covers[1:]
        for stale in old_covers:
            stale.unlink()

        if old_id in listened_ids:
            listened_ids.discard(old_id)
            listened_ids.add(new_id)
            save_listened()

        if old_id in overrides:
            overrides[new_id] = overrides.pop(old_id)
            save_overrides()

        if any(entry["audiobook_id"] == old_id for entry in history):
            for entry in history:
                if entry["audiobook_id"] == old_id:
                    entry["audiobook_id"] = new_id
            save_history()

    _replace_book_in_models(old_id, new_book)
    _replace_summary(old_id, new_book)
    return new_book


def _auto_cover_for(book: AudioBook):
    # Mirrors AudioBook._build(): a flat collection's "own folder" is really
    # the shared collection folder, whose cover.jpg belongs to the
    # collection, not to this one episode.
    leaf_dir = book.tracks[0].file.parent
    folder_cover_image = None if book.group_kind == "file" else AudioBook.folder_cover(leaf_dir)
    image = folder_cover_image or TinyTag.get(str(book.tracks[0].file), image=True).get_image()
    return AudioBook.persist_cover(AudioBook.cover_path_for(book.id), image)


def _rename_album_leaf(book: AudioBook, new_title: str) -> AudioBook:
    leaf_dir = book.tracks[0].file.parent
    for track in book.tracks:
        write_tag(track.file, "album", new_title)

    new_leaf_dir = leaf_dir.parent / sanitize_filename(new_title)
    if new_leaf_dir != leaf_dir:
        if new_leaf_dir.exists():
            raise FileExistsError(new_leaf_dir)
        leaf_dir.rename(new_leaf_dir)
    else:
        new_leaf_dir = leaf_dir

    rescanned = AudioBook.from_leaf_dir(new_leaf_dir, AUDIOBOOKS_ROOT, _protected_cover_ids())
    if len(rescanned) != 1:
        raise ValueError("Renamed folder no longer resolves to exactly one audiobook.")
    return rescanned[0]


def _rename_flat_file(book: AudioBook, new_title: str) -> AudioBook:
    old_file = book.tracks[0].file
    write_tag(old_file, "title", new_title)

    new_file = old_file.parent / f"{sanitize_filename(new_title)}{old_file.suffix}"
    if new_file != old_file:
        if new_file.exists():
            raise FileExistsError(new_file)
        old_file.rename(new_file)
    else:
        new_file = old_file

    rescanned = AudioBook.from_leaf_dir(new_file.parent, AUDIOBOOKS_ROOT, _protected_cover_ids())
    match = next((b for b in rescanned if b.tracks[0].file == new_file), None)
    if match is None:
        raise ValueError("Renamed file not found after rescanning its folder.")
    return match


def _move_book(book: AudioBook, new_collection_name: str) -> AudioBook:
    target_root = AUDIOBOOKS_ROOT / new_collection_name
    target_root.mkdir(parents=True, exist_ok=True)

    if book.group_kind == "album":
        leaf_dir = book.tracks[0].file.parent
        new_leaf_dir = target_root / leaf_dir.name
        if new_leaf_dir.exists():
            raise FileExistsError(new_leaf_dir)
        leaf_dir.rename(new_leaf_dir)
        rescanned = AudioBook.from_leaf_dir(new_leaf_dir, AUDIOBOOKS_ROOT, _protected_cover_ids())
        if len(rescanned) != 1:
            raise ValueError("Moved folder no longer resolves to exactly one audiobook.")
        return rescanned[0]

    old_file = book.tracks[0].file
    new_file = target_root / old_file.name
    if new_file.exists():
        raise FileExistsError(new_file)
    old_file.rename(new_file)
    rescanned = AudioBook.from_leaf_dir(target_root, AUDIOBOOKS_ROOT, _protected_cover_ids())
    match = next((b for b in rescanned if b.tracks[0].file == new_file), None)
    if match is None:
        raise ValueError("Moved file not found after rescanning its folder.")
    return match


@app.route("/ping", methods=["GET"])
def ping_pong():
    return jsonify("pong!")


def _with_overrides(summary: dict) -> dict:
    override = overrides.get(summary["id"], {})
    collection_override = overrides.get(_collection_id(summary["collection"]), {})
    return {
        **summary,
        "listened": summary["id"] in listened_ids,
        "hidden": override.get("hidden", False),
        "episode_number": override.get("episode_number", summary["episode_number"]),
        "collection_hidden": collection_override.get("hidden", False),
    }


@app.route("/audiobooks", methods=["GET"])
def all_audiobooks():
    return jsonify({"status": "success", "audiobooks": [_with_overrides(book) for book in audio_books]})


@app.route("/audiobooks/<audiobook_id>/listened", methods=["PUT"])
def set_listened(audiobook_id):
    if audiobook_id not in audio_books_by_id:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    listened = bool((request.json or {}).get("listened", True))
    if listened:
        listened_ids.add(audiobook_id)
    else:
        listened_ids.discard(audiobook_id)
    save_listened()

    return jsonify({"status": "success", "listened": listened}), 200


@app.route("/audiobooks/<audiobook_id>/hidden", methods=["PUT"])
def set_hidden(audiobook_id):
    if audiobook_id not in audio_books_by_id:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    hidden = bool((request.json or {}).get("hidden", True))
    _set_override_flag(audiobook_id, "hidden", hidden)

    return jsonify({"status": "success", "hidden": hidden}), 200


@app.route("/audiobooks/<audiobook_id>/episode_number", methods=["PUT"])
def set_episode_number(audiobook_id):
    if audiobook_id not in audio_books_by_id:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    raw = (request.json or {}).get("episode_number")
    entry = overrides.setdefault(audiobook_id, {})
    if raw is None:
        entry.pop("episode_number", None)
    else:
        try:
            entry["episode_number"] = int(raw)
        except (TypeError, ValueError):
            return jsonify({"status": "failure", "message": "episode_number must be an integer."}), 400
    if not entry:
        overrides.pop(audiobook_id, None)
    save_overrides()

    return jsonify(
        {"status": "success", "episode_number": overrides.get(audiobook_id, {}).get("episode_number")}
    ), 200


@app.route("/audiobooks/<audiobook_id>", methods=["PATCH"])
def rename_audiobook(audiobook_id):
    book = audio_books_by_id.get(audiobook_id)
    if book is None:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    new_title = (request.json or {}).get("title", "").strip()
    if not new_title:
        return jsonify({"status": "failure", "message": "Title must not be empty."}), 400
    if book.group_kind not in ("album", "file"):
        return jsonify({"status": "failure", "message": t("rename_unsupported")}), 400

    try:
        if book.group_kind == "album":
            new_book = _rename_album_leaf(book, new_title)
        else:
            new_book = _rename_flat_file(book, new_title)
    except FileExistsError:
        return jsonify({"status": "failure", "message": t("target_exists")}), 409
    except (ValueError, UnsupportedTagFormat) as e:
        return jsonify({"status": "failure", "message": str(e)}), 400

    new_book = migrate_book_state(audiobook_id, new_book)
    return jsonify({"status": "success", "audiobook": _with_overrides(_book_summary(new_book))}), 200


@app.route("/audiobooks/<audiobook_id>/collection", methods=["PATCH"])
def move_audiobook_collection(audiobook_id):
    book = audio_books_by_id.get(audiobook_id)
    if book is None:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    raw_collection = (request.json or {}).get("collection", "").strip()
    if not raw_collection:
        return jsonify({"status": "failure", "message": t("collection_empty")}), 400
    if book.group_kind not in ("album", "file"):
        return jsonify({"status": "failure", "message": t("rename_unsupported")}), 400

    try:
        new_collection_name = sanitize_filename(raw_collection)
        if new_collection_name == book.collection:
            return jsonify({"status": "success", "audiobook": _with_overrides(_book_summary(book))}), 200
        new_book = _move_book(book, new_collection_name)
    except FileExistsError:
        return jsonify({"status": "failure", "message": t("target_exists")}), 409
    except ValueError as e:
        return jsonify({"status": "failure", "message": str(e)}), 400

    _refresh_collection_covers()
    new_book = migrate_book_state(audiobook_id, new_book)
    return jsonify({"status": "success", "audiobook": _with_overrides(_book_summary(new_book))}), 200


@app.route("/collections/<collection_name>", methods=["PATCH"])
def rename_collection(collection_name):
    old_root = AUDIOBOOKS_ROOT / collection_name
    if not old_root.is_dir():
        return jsonify({"status": "failure", "message": t("unknown_collection")}), 404

    raw_name = (request.json or {}).get("name", "").strip()
    if not raw_name:
        return jsonify({"status": "failure", "message": t("name_empty")}), 400

    try:
        new_name = sanitize_filename(raw_name)
    except ValueError as e:
        return jsonify({"status": "failure", "message": str(e)}), 400

    if new_name == collection_name:
        return jsonify({"status": "success", "collection": collection_name}), 200

    new_root = AUDIOBOOKS_ROOT / new_name
    if new_root.exists():
        return jsonify({"status": "failure", "message": t("target_exists")}), 409

    old_books = [b for b in audio_books_models if b.collection == collection_name]
    old_root.rename(new_root)

    leaf_dirs = localstorage.client.audiobooks(new_root)
    protected_ids = _protected_cover_ids()
    new_books = [book for leaf in leaf_dirs for book in AudioBook.from_leaf_dir(leaf, AUDIOBOOKS_ROOT, protected_ids)]
    new_by_relpath = {str(b.tracks[0].file.relative_to(new_root)): b for b in new_books}

    for old_book in old_books:
        rel = str(old_book.tracks[0].file.relative_to(old_root))
        new_book = new_by_relpath.get(rel)
        if new_book is None:
            logger.error(
                "Could not match %s after renaming collection %r -> %r", rel, collection_name, new_name
            )
            continue
        migrate_book_state(old_book.id, new_book)

    _refresh_collection_covers()
    return jsonify({"status": "success", "collection": new_name}), 200


@app.route("/audiobooks/<audiobook_id>/cover", methods=["POST"])
def upload_audiobook_cover(audiobook_id):
    book = audio_books_by_id.get(audiobook_id)
    if book is None:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    file = request.files.get("cover")
    if file is None:
        return jsonify({"status": "failure", "message": "No file uploaded."}), 400

    for old in COVERS_ROOT.glob(f"{audiobook_id}.*"):
        old.unlink()
    saved = AudioBook.persist_cover(AudioBook.cover_path_for(audiobook_id), file.read())
    if saved is None:
        return jsonify({"status": "failure", "message": "Unsupported image format."}), 400

    _set_manual_cover(audiobook_id, True)
    updated = replace(book, cover=saved)
    _replace_book_in_models(audiobook_id, updated)
    _replace_summary(audiobook_id, updated)
    return jsonify({"status": "success", "audiobook": _with_overrides(_book_summary(updated))}), 200


@app.route("/audiobooks/<audiobook_id>/cover", methods=["DELETE"])
def delete_audiobook_cover(audiobook_id):
    book = audio_books_by_id.get(audiobook_id)
    if book is None:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    for old in COVERS_ROOT.glob(f"{audiobook_id}.*"):
        old.unlink()
    _set_manual_cover(audiobook_id, False)
    updated = replace(book, cover=_auto_cover_for(book))
    _replace_book_in_models(audiobook_id, updated)
    _replace_summary(audiobook_id, updated)
    return jsonify({"status": "success", "audiobook": _with_overrides(_book_summary(updated))}), 200


@app.route("/audiobooks/<audiobook_id>/cover/search", methods=["POST"])
def search_audiobook_cover(audiobook_id):
    book = audio_books_by_id.get(audiobook_id)
    if book is None:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    query = build_query(book)
    reference_title = clean_search_title(book.album)
    url = (
        search_audible(query, reference_title)
        or search_itunes(query, reference_title)
        or search_youtube(query, reference_title)
    )
    if not url:
        return jsonify({"status": "failure", "message": t("no_cover_found")}), 404

    saved = download_cover(url, audiobook_id)
    if saved is None:
        return jsonify({"status": "failure", "message": t("cover_download_failed")}), 502

    _set_manual_cover(audiobook_id, True)
    updated = replace(book, cover=saved)
    _replace_book_in_models(audiobook_id, updated)
    _replace_summary(audiobook_id, updated)
    return jsonify({"status": "success", "audiobook": _with_overrides(_book_summary(updated))}), 200


@app.route("/collections/<collection_name>/cover", methods=["POST"])
def upload_collection_cover(collection_name):
    if collection_name not in {b.collection for b in audio_books_models}:
        return jsonify({"status": "failure", "message": t("unknown_collection")}), 404

    file = request.files.get("cover")
    if file is None:
        return jsonify({"status": "failure", "message": "No file uploaded."}), 400

    collection_id = _collection_id(collection_name)
    for old in COVERS_ROOT.glob(f"{collection_id}.*"):
        old.unlink()
    saved = AudioBook.persist_cover(AudioBook.cover_path_for(collection_id), file.read())
    if saved is None:
        return jsonify({"status": "failure", "message": "Unsupported image format."}), 400

    _set_manual_cover(collection_id, True)
    collection_covers[collection_name] = _versioned_cover_uri(saved)
    _refresh_summaries_for_collection(collection_name)
    return jsonify({"status": "success", "collection_cover_uri": collection_covers[collection_name]}), 200


@app.route("/collections/<collection_name>/cover", methods=["DELETE"])
def delete_collection_cover(collection_name):
    if collection_name not in {b.collection for b in audio_books_models}:
        return jsonify({"status": "failure", "message": t("unknown_collection")}), 404

    collection_id = _collection_id(collection_name)
    for old in COVERS_ROOT.glob(f"{collection_id}.*"):
        old.unlink()
    _set_manual_cover(collection_id, False)

    fresh = AudioBook.collection_cover_relative(AUDIOBOOKS_ROOT, collection_name)
    if fresh:
        collection_covers[collection_name] = _versioned_cover_uri(AudioBook.covers / fresh)
    else:
        collection_covers.pop(collection_name, None)
    _refresh_summaries_for_collection(collection_name)

    cover_uri = str(collection_covers[collection_name]) if collection_name in collection_covers else None
    return jsonify({"status": "success", "collection_cover_uri": cover_uri}), 200


@app.route("/collections/<collection_name>/hidden", methods=["PUT"])
def set_collection_hidden(collection_name):
    if collection_name not in {b.collection for b in audio_books_models}:
        return jsonify({"status": "failure", "message": t("unknown_collection")}), 404

    hidden = bool((request.json or {}).get("hidden", True))
    _set_override_flag(_collection_id(collection_name), "hidden", hidden)

    return jsonify({"status": "success", "hidden": hidden}), 200


@app.route("/audiobooks/<audiobook_id>", methods=["GET"])
def audiobook_detail(audiobook_id):
    audiobook = audio_books_by_id.get(audiobook_id)
    if audiobook is None:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    sorted_track_list = sorted_tracks(audiobook)
    tracks = [{"index": i, "title": t.title, "duration": t.duration} for i, t in enumerate(sorted_track_list)]
    total_duration = sum(t.duration for t in sorted_track_list)

    # Books with units (stories, advent days) are rarely uploaded as a whole: preselect
    # the unit after the one uploaded last (to any tonie), see track_units.next_selection.
    units = track_units.units(sorted_track_list)
    next_units = None
    if units:
        last = next((e for e in reversed(history) if e["audiobook_id"] == audiobook.id), None)
        next_units = track_units.next_selection(units, last["track_indexes"] if last else None)
        if last:
            next_units["last_upload"] = {"at": last["at"], "tonie_name": last["tonie_name"]}

    return jsonify(
        {
            "status": "success",
            "audiobook": {
                "id": audiobook.id,
                "artist": _display_artist(audiobook),
                "title": audiobook.album,
                "collection": audiobook.collection,
                "cover_uri": _versioned_cover_uri(audiobook.cover) if audiobook.cover else None,
                "listened": audiobook.id in listened_ids,
                "tracks": tracks,
                "units": units,
                "next_units": next_units,
                "total_duration": total_duration,
            },
        }
    )


@app.route("/audiobooks/<audiobook_id>/tracks/<int:track_index>/audio", methods=["GET"])
def track_audio(audiobook_id, track_index):
    audiobook = audio_books_by_id.get(audiobook_id)
    if audiobook is None:
        return jsonify({"status": "failure", "message": "Unknown audiobook id."}), 404

    tracks = sorted_tracks(audiobook)
    if not 0 <= track_index < len(tracks):
        return jsonify({"status": "failure", "message": "Track index out of range."}), 404

    file = tracks[track_index].file
    guessed, _ = mimetypes.guess_type(str(file))
    mimetype = AUDIO_MIMETYPES.get(file.suffix.lower()) or guessed or "application/octet-stream"
    return send_file(file, mimetype=mimetype, conditional=True)


@app.route("/creativetonies", methods=["GET"])
def all_creativetonies():
    # Fetched fresh on every request (unlike the module-level `creative_tonies`
    # below, which is only used to look up a tonie's id/household - those
    # don't change - and would otherwise silently keep serving whatever
    # chapter counts/free space existed at process start, hours or days
    # before the most recent upload or deletion).
    return jsonify({"status": "success", "creativetonies": tonie_cloud_reader.creativetonies()})


@app.route("/mytonie-overview", methods=["GET"])
def mytonie_overview():
    # Deliberately not "/mytonie" - that's the frontend's own route (see
    # client/src/router.js) for the page itself. A same-named backend route
    # would win over the catch-all frontend() route below on a direct
    # load/reload of /mytonie, serving this JSON instead of index.html.
    try:
        content_tonies = tonie_cloud_reader.content_tonies()
        content_tonies_supported = True
    except NotImplementedError:
        content_tonies = []
        content_tonies_supported = False

    try:
        return jsonify(
            {
                "status": "success",
                "me": tonie_cloud_reader.me(),
                "households": tonie_cloud_reader.households(),
                "tonieboxes": tonie_cloud_reader.tonieboxes(),
                "creativetonies": tonie_cloud_reader.creativetonies(),
                "content_tonies": content_tonies,
                "content_tonies_supported": content_tonies_supported,
            }
        )
    except GraphQLError as e:
        logger.error("Loading the mytonie overview via GraphQL failed: %s", e)
        return jsonify({"status": "failure", "message": str(e)}), 502


def _find_toniebox(toniebox_id: str):
    return next((box for box in tonie_cloud_reader.tonieboxes() if box.id == toniebox_id), None)


@app.route("/contenttonies/<content_tonie_id>", methods=["GET"])
def content_tonie_detail(content_tonie_id):
    try:
        tonie = next((t for t in tonie_cloud_reader.content_tonies() if t.id == content_tonie_id), None)
    except NotImplementedError as e:
        return jsonify({"status": "failure", "message": str(e)}), 501
    if tonie is None:
        return jsonify({"status": "failure", "message": "Unknown content tonie id."}), 404

    try:
        detail = tonie_cloud_reader.content_tonie_detail(tonie)
    except GraphQLError as e:
        logger.error("Loading detail for content tonie %s failed: %s", content_tonie_id, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success", "content_tonie": detail}), 200


@app.route("/tonieboxes/<toniebox_id>", methods=["PATCH"])
def rename_toniebox(toniebox_id):
    toniebox = _find_toniebox(toniebox_id)
    if toniebox is None:
        return jsonify({"status": "failure", "message": "Unknown toniebox id."}), 404

    new_name = (request.json or {}).get("name", "").strip()
    if not new_name:
        return jsonify({"status": "failure", "message": t("name_empty")}), 400

    try:
        updated = tonie_cloud_api.rename_toniebox(toniebox, new_name)
    except UploadError as e:
        logger.error("Renaming toniebox %s failed: %s", toniebox.name, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success", "toniebox": updated}), 200


@app.route("/households/<household_id>", methods=["PATCH"])
def rename_household(household_id):
    if not any(h.id == household_id for h in tonie_cloud_reader.households()):
        return jsonify({"status": "failure", "message": "Unknown household id."}), 404

    new_name = (request.json or {}).get("name", "").strip()
    if not new_name:
        return jsonify({"status": "failure", "message": t("name_empty")}), 400

    try:
        updated = tonie_cloud_api.rename_household(household_id, new_name)
    except UploadError as e:
        logger.error("Renaming household %s failed: %s", household_id, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success", "household": updated}), 200


def _find_tonie(tonie_id: str) -> Optional[Tonie]:
    return next((t for t in creative_tonies if t.id == tonie_id), None)


@app.route("/creativetonies/<tonie_id>", methods=["PATCH"])
def rename_creativetonie(tonie_id):
    tonie = _find_tonie(tonie_id)
    if tonie is None:
        return jsonify({"status": "failure", "message": "Unknown tonie id."}), 404

    new_name = (request.json or {}).get("name", "").strip()
    if not new_name:
        return jsonify({"status": "failure", "message": t("name_empty")}), 400

    try:
        updated = tonie_cloud_api.rename_creativetonie(tonie, new_name)
    except UploadError as e:
        logger.error("Renaming tonie %s failed: %s", tonie.name, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success", "tonie": updated}), 200


@app.route("/creativetonies/<tonie_id>/chapters", methods=["DELETE"])
def clear_tonie_chapters(tonie_id):
    tonie = _find_tonie(tonie_id)
    if tonie is None:
        return jsonify({"status": "failure", "message": "Unknown tonie id."}), 404

    try:
        tonie_cloud_api.assign_chapters(tonie, [])
    except UploadError as e:
        logger.error("Clearing chapters on %s failed: %s", tonie.name, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success"}), 200


@app.route("/creativetonies/<tonie_id>/chapters/<chapter_id>", methods=["DELETE"])
def delete_tonie_chapter(tonie_id, chapter_id):
    tonie = _find_tonie(tonie_id)
    if tonie is None:
        return jsonify({"status": "failure", "message": "Unknown tonie id."}), 404

    try:
        tonie_cloud_api.remove_chapter(tonie, chapter_id)
    except UploadError as e:
        logger.error("Removing a chapter from %s failed: %s", tonie.name, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success"}), 200


@app.route("/creativetonies/<tonie_id>/chapters/order", methods=["PUT"])
def reorder_tonie_chapters(tonie_id):
    tonie = _find_tonie(tonie_id)
    if tonie is None:
        return jsonify({"status": "failure", "message": "Unknown tonie id."}), 404

    chapter_ids = (request.json or {}).get("chapter_ids")
    if not isinstance(chapter_ids, list) or not chapter_ids:
        return jsonify({"status": "failure", "message": "chapter_ids must be a non-empty list."}), 400

    try:
        tonie_cloud_api.reorder_chapters(tonie, chapter_ids)
    except UploadError as e:
        logger.error("Reordering chapters on %s failed: %s", tonie.name, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success"}), 200


def _upload_book(tonie: Tonie, book: AudioBook, mode: str = "replace", track_indexes=None,
                 progress=None, check_cancel=None, lang: Optional[str] = None) -> None:
    """
    Normalize and upload the tracks of `book` (all, or those at `track_indexes` in
    sorted_tracks order), put them on `tonie` (replacing or appending to its chapters)
    and record the upload. Raises UploadError (or Cancelled from `check_cancel`).
    """
    tracks = sorted_tracks(book)
    if isinstance(track_indexes, list):
        wanted = {int(i) for i in track_indexes}
        selected = [t for i, t in enumerate(tracks) if i in wanted]
    else:
        selected = tracks
    if not selected:
        raise UploadError(t("no_tracks_to_upload", lang))

    chapters = []
    for track in selected:
        if check_cancel:
            check_cancel()
        with loudness.normalized(track.file) as file:
            chapters.append(tonie_cloud_api.upload_track(replace(track, file=file)))
        if progress:
            progress(len(chapters), len(selected))

    if check_cancel:
        check_cancel()
    tonie_cloud_api.assign_chapters(tonie, chapters, append=mode == "append")
    # A book uploaded in parts (I/II/III, advent days) counts as listened once its end is on a tonie.
    if selected[-1] is tracks[-1]:
        listened_ids.add(book.id)
        save_listened()
    _record_history(tonie, book, mode, track_indexes)
    logger.info("Uploaded %r (%d tracks) to %r", book.album, len(selected), tonie.name)


def _run_upload_job(job: dict, progress, check_cancel) -> None:
    tonie = _find_tonie(job["tonie_id"])
    book = audio_books_by_id.get(job["audiobook_id"])
    if tonie is None or book is None:
        raise UploadError(t("tonie_or_book_gone", job.get("lang")))
    _upload_book(tonie, book, job["mode"], job["track_indexes"], progress, check_cancel, job.get("lang"))


UPLOAD_JOBS_FILE = Path("data/upload_jobs.json")
upload_queue = upload_jobs.UploadQueue(UPLOAD_JOBS_FILE, _run_upload_job)


@app.route("/upload/jobs", methods=["GET"])
def list_upload_jobs():
    return jsonify({"status": "success", "jobs": upload_queue.jobs()}), 200


@app.route("/upload/jobs", methods=["POST"])
def create_upload_job():
    """Queue an upload; it runs on the server even if the browser is closed."""
    body = request.json or {}
    tonie = _find_tonie(body.get("tonie_id"))
    book = audio_books_by_id.get(body.get("audiobook_id"))
    if tonie is None or book is None:
        return jsonify({"status": "failure", "message": "Unknown tonie or audiobook id."}), 400

    track_count = len(sorted_tracks(book))
    track_indexes = body.get("track_indexes")
    if isinstance(track_indexes, list):
        track_indexes = sorted({int(i) for i in track_indexes if 0 <= int(i) < track_count})
        if not track_indexes:
            return jsonify({"status": "failure", "message": t("no_tracks_selected")}), 400
    else:
        track_indexes = None

    job = upload_queue.submit(
        tonie_id=tonie.id,
        tonie_name=tonie.name,
        audiobook_id=book.id,
        title=(_summary_by_id(book.id) or {}).get("title") or book.album,
        mode="append" if body.get("mode") == "append" else "replace",
        track_indexes=track_indexes,
        total=len(track_indexes) if track_indexes is not None else track_count,
        lang=request_lang(),
    )
    return jsonify({"status": "success", "job": job}), 202


@app.route("/upload/jobs/<job_id>", methods=["DELETE"])
def cancel_upload_job(job_id):
    """Cancel a queued job, or stop a running one before its next track."""
    job = upload_queue.cancel(job_id)
    if job is None:
        return jsonify({"status": "failure", "message": "Unknown job id."}), 404
    return jsonify({"status": "success", "job": job}), 200


def _record_history(tonie: Tonie, book: AudioBook, mode: str, track_indexes) -> None:
    track_count = len(book.tracks)
    if isinstance(track_indexes, list):
        track_indexes = sorted({int(i) for i in track_indexes})
        if len(track_indexes) == track_count:
            track_indexes = None  # all tracks - keep re-uploads robust against added tracks
    else:
        track_indexes = None
    history.append(
        {
            "id": uuid.uuid4().hex,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tonie_id": tonie.id,
            "tonie_name": tonie.name,
            "audiobook_id": book.id,
            "title": book.album,
            "collection": book.collection,
            "mode": "append" if mode == "append" else "replace",
            "track_indexes": track_indexes,
        }
    )
    save_history()


def _summary_by_id(audiobook_id: str) -> Optional[dict]:
    summary = next((s for s in audio_books if s["id"] == audiobook_id), None)
    return _with_overrides(summary) if summary else None


def _episode_sort_key(summary: dict):
    # Same order as the library and webmcp.js: numbered episodes first, then by title.
    number = summary["episode_number"]
    return (number is None, number if number is not None else 0, summary["title"].lower())


def _next_episode(tonie_id: str):
    """
    (next summary, current summary, message) for the episode following whatever
    was put on `tonie_id` last. next is None when there is nothing to suggest.
    """
    last = next(
        (e for e in reversed(history) if e["tonie_id"] == tonie_id and e["audiobook_id"] in audio_books_by_id),
        None,
    )
    if last is None:
        return None, None, t("no_history")

    current = _summary_by_id(last["audiobook_id"])
    series = sorted(
        (
            s for s in (_with_overrides(x) for x in audio_books)
            if s["collection"] == current["collection"] and (not s["hidden"] or s["id"] == current["id"])
        ),
        key=_episode_sort_key,
    )
    position = next(i for i, s in enumerate(series) if s["id"] == current["id"])
    if position + 1 >= len(series):
        return None, current, t("last_episode", title=current["title"], collection=current["collection"])
    return series[position + 1], current, None


@app.route("/creativetonies/<tonie_id>/history", methods=["GET"])
def tonie_history(tonie_id):
    entries = []
    for entry in reversed(history):
        if entry["tonie_id"] != tonie_id:
            continue
        summary = _summary_by_id(entry["audiobook_id"])
        entries.append(
            {
                **entry,
                "available": summary is not None,
                "title": summary["title"] if summary else entry["title"],
                "cover_uri": (summary["cover_uri"] or summary["collection_cover_uri"]) if summary else None,
            }
        )
    return jsonify({"status": "success", "history": entries}), 200


@app.route("/creativetonies/<tonie_id>/next-episode", methods=["GET"])
def tonie_next_episode(tonie_id):
    upcoming, current, message = _next_episode(tonie_id)
    return jsonify({"status": "success", "next": upcoming, "current": current, "message": message}), 200


@app.route("/creativetonies/<tonie_id>/next-episode", methods=["POST"])
def upload_tonie_next_episode(tonie_id):
    """
    Server-side "put the next episode on this tonie" (replacing its chapters) -
    for scheduled runs without a browser, e.g. a DSM task:
    curl -X POST https://<host>/creativetonies/<id>/next-episode
    """
    tonie = _find_tonie(tonie_id)
    if tonie is None:
        return jsonify({"status": "failure", "message": "Unknown tonie id."}), 404

    upcoming, _, message = _next_episode(tonie_id)
    if upcoming is None:
        logger.info("Next episode for tonie %r skipped: %s", tonie.name, message)
        return jsonify({"status": "failure", "message": message}), 409

    book = audio_books_by_id[upcoming["id"]]
    try:
        _upload_book(tonie, book)
    except UploadError as e:
        logger.error("Uploading next episode %r to %r failed: %s", book.album, tonie.name, e)
        return jsonify({"status": "failure", "message": str(e)}), 502

    return jsonify({"status": "success", "tonie": tonie.name, "title": book.album}), 200


@app.route("/assets/covers/<path:filename>")
def cover_asset(filename):
    # Cover filenames are content-independent hashes and get reused in place
    # (rename/upload/delete/fetch all write to the same <id>.* path) - Flask's
    # default 12h Cache-Control would have browsers keep showing a stale
    # image after such a change without even asking the server. Force
    # revalidation on every request instead (still cheap: a 304 when the
    # file is actually unchanged, via the ETag/Last-Modified Flask adds).
    return send_from_directory(COVERS_ROOT, filename, cache_timeout=0, conditional=True)


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def frontend(path):
    # index.html and manifest.json go through frontend_config, which applies
    # APP_NAME/APP_LANG/WEBMCP_PARENTS from the environment (Docker image).
    if path == "manifest.json" and (FRONTEND_DIST / path).is_file():
        return Response(
            frontend_config.render_manifest(FRONTEND_DIST / path), mimetype="application/manifest+json"
        )
    if path and path != "index.html" and (FRONTEND_DIST / path).is_file():
        return send_from_directory(FRONTEND_DIST, path)
    response = Response(frontend_config.render_index(FRONTEND_DIST / "index.html"), mimetype="text/html")
    response.headers["Cache-Control"] = "no-cache"
    return response


# Started last: a job resumed from data/upload_jobs.json may run right away and needs
# every function above to exist.
upload_queue.start()

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("TONIE_AUDIO_MATCH_BACKEND_PORT", 5000)),
        use_reloader=False,
    )
