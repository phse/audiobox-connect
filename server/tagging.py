"""
Thin write-side wrapper around mutagen's "easy" tag interface. TinyTag (used
everywhere else in this project) is read-only, so a rename that needs to
change what's actually displayed - the ID3 "album"/"title" tag, not just the
filename - goes through here instead.
"""
from pathlib import Path

from mutagen import MutagenError
from mutagen.easymp4 import EasyMP4
from mutagen.mp3 import EasyMP3


class UnsupportedTagFormat(Exception):
    pass


_OPENERS = {".mp3": EasyMP3, ".m4a": EasyMP4}


def write_tag(file: Path, field: str, value: str) -> None:
    opener = _OPENERS.get(file.suffix.lower())
    if opener is None:
        raise UnsupportedTagFormat(f"Cannot write tags for {file.suffix} files ({file})")

    try:
        audio = opener(str(file))
        audio[field] = value
        audio.save()
    except MutagenError as e:
        raise UnsupportedTagFormat(f"Could not write {field!r} tag on {file}: {e}") from e
