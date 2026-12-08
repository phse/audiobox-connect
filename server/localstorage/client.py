import logging
import signal
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Set

from tinytag import TinyTag

logger = logging.getLogger(__name__)
AUDIO_EXTENSIONS = [".mp3", ".m4a", ".wma"]
METADATA_READ_TIMEOUT_SECONDS = 15
EXCLUSION_MARKER = ".notonie"


class MetadataReadTimeout(Exception):
    pass


def _raise_timeout(signum, frame):
    raise MetadataReadTimeout()


@dataclass
class AudioTag:
    album: str
    artist: str
    title: str
    track: int
    disc: int
    duration: float


SYSTEM_DIR_PREFIX = "@"  # Synology housekeeping dirs, e.g. @eaDir thumbnail caches


def audiobooks(root: Path) -> Set[Path]:
    all_dirs = [d for d in root.glob("**/") if not any(part.startswith(SYSTEM_DIR_PREFIX) for part in d.relative_to(root).parts)]
    excluded = {d for d in all_dirs if (d / EXCLUSION_MARKER).exists()}

    def is_excluded(directory: Path) -> bool:
        return any(directory == ex or ex in directory.parents for ex in excluded)

    all_audiobooks = set()
    for dir in all_dirs:
        if is_excluded(dir):
            continue
        if dir.parent in all_audiobooks:
            all_audiobooks.remove(dir.parent)
        all_audiobooks.add(dir)

    if excluded:
        logger.info("Excluded %d folder(s) marked with %s", len(excluded), EXCLUSION_MARKER)

    return all_audiobooks


def audiofiles(album: Path) -> Set[Path]:
    return {track for track in album.glob("*.*") if track.suffix in AUDIO_EXTENSIONS}


def _as_int(value, default=None):
    if value is None:
        return default
    try:
        return int(str(value).strip())
    except ValueError:
        return default


def metadata(file: Path) -> AudioTag:
    # SIGALRM-based timeouts only work in the interpreter's main thread. The
    # big startup scan always runs there, but a single-file/single-folder
    # rescan triggered by a rename/move request can run on a gunicorn
    # gthread worker thread - skip the alarm there rather than crash; a
    # handful of files is a much smaller hang risk than the full library.
    use_alarm = threading.current_thread() is threading.main_thread()
    if use_alarm:
        previous_handler = signal.signal(signal.SIGALRM, _raise_timeout)
        signal.alarm(METADATA_READ_TIMEOUT_SECONDS)
    try:
        tags = TinyTag.get(str(file))
    finally:
        if use_alarm:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous_handler)

    logger.debug("Fetched metadata for file '%s': %s", file, tags)

    return AudioTag(
        album=tags.album,
        artist=tags.albumartist,
        title=tags.title,
        track=_as_int(tags.track, default=0),
        disc=_as_int(tags.disc),
        duration=tags.duration or 0.0,
    )
