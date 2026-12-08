import imghdr
import logging
import re
from dataclasses import dataclass
from hashlib import sha512
from io import BytesIO
from pathlib import Path
from typing import ClassVar, List, Optional

from tinytag import TinyTag

from localstorage.client import audiofiles, metadata

logger = logging.getLogger(__name__)

FILENAME_LEADING_NUMBER_RE = re.compile(r"^\d+\s*[-.]\s*")
EPISODE_MARKER_RE = re.compile(r"\(S(\d+)[/_](\d+)\)\s*$")
CHAPTER_PREFIX_RE = re.compile(r"^\s*(kapitel|chapter)\s*\d+\s*[:_\-]\s*", re.IGNORECASE)
TRAILING_TEIL_RE = re.compile(r"\s*[\(\[]?\s*(teil|part)\s*\d+\s*[\)\]]?\s*$", re.IGNORECASE)
YEAR_RE = re.compile(r"\(\d{4}\)")
CD_PREFIX_RE = re.compile(r"(?i)^\s*(cd|disc)\s*\d+\s*[-_]?\s*")
LEADING_NUMBER_RE = re.compile(r"\d{1,4}")
GENERIC_TITLE_RE = re.compile(r"^(track\s*\d+|\d+)$", re.IGNORECASE)
CD_FOLDER_RE = re.compile(r"^\s*(?:cd|disc)\s*0*(\d+)\s*$", re.IGNORECASE)
FOLDER_COVER_FILENAMES = frozenset({"cover.jpg", "cover.jpeg", "cover.png"})


def strip_teil_suffix(title: Optional[str]) -> str:
    return TRAILING_TEIL_RE.sub("", title or "").strip()


def is_generic_title(title: Optional[str], collection: str) -> bool:
    if not title:
        return True
    stripped = title.strip()
    if stripped.lower() == collection.strip().lower():
        return True
    return bool(GENERIC_TITLE_RE.match(stripped))


INVALID_FILENAME_CHARS_RE = re.compile(r'[/\\:*?"<>|\x00-\x1f]')


def sanitize_filename(name: str) -> str:
    cleaned = INVALID_FILENAME_CHARS_RE.sub("", name).strip(" .")
    if not cleaned:
        raise ValueError("Name is empty after removing characters invalid in a filename.")
    return cleaned


def title_from_filename(file: Path, collection: str) -> str:
    name = FILENAME_LEADING_NUMBER_RE.sub("", file.stem)
    collection_prefix_re = re.compile(rf"^{re.escape(collection)}\s*[-:]\s*", re.IGNORECASE)
    name = collection_prefix_re.sub("", name)
    return name.strip() or file.stem


def extract_episode_number(text: Optional[str]) -> Optional[int]:
    if not text:
        return None
    cleaned = YEAR_RE.sub("", text)
    cleaned = CD_PREFIX_RE.sub("", cleaned)
    match = LEADING_NUMBER_RE.search(cleaned)
    return int(match.group()) if match else None


@dataclass(frozen=True)
class AudioTrack:
    album: str
    title: str
    track: int
    file: Path
    duration: float


@dataclass(frozen=True)
class AudioBook:
    covers: ClassVar[Path] = Path("assets/covers")

    id: str
    album: str
    album_no: int
    artist: str
    collection: str
    episode_number: Optional[int]
    cover: Optional[Path]
    tracks: List[AudioTrack]
    group_kind: str

    @property
    def cover_relative(self) -> Optional[Path]:
        if not self.cover:
            return

        return self.cover.relative_to(self.covers)

    @classmethod
    def from_leaf_dir(cls, leaf_dir: Path, root: Path, protected_ids: frozenset = frozenset()) -> List["AudioBook"]:
        tracks_files = audiofiles(leaf_dir)
        if not tracks_files:
            logger.error("Album without tracks or no tracks with expected extension: %s", leaf_dir)
            return []

        tagged = []
        for file in tracks_files:
            try:
                tags = metadata(file)
            except Exception as e:
                logger.error("Skipping unreadable track %s: %s", file, e)
                continue
            tagged.append((file, tags))

        if not tagged:
            logger.error("Album without any readable tracks: %s", leaf_dir)
            return []

        # audiofiles() returns a Set[Path], whose iteration order is not
        # stable across runs. Sort once here so every "first track" picked
        # below (for ids, cover art, artist/disc metadata, ...) is
        # deterministic instead of flickering between restarts.
        tagged.sort(key=lambda pair: str(pair[0]))

        collection = leaf_dir.relative_to(root).parts[0]

        books = []
        for group_key, group in cls._group_tracks(leaf_dir, root, tagged):
            book = cls._build(leaf_dir, collection, group_key, group, protected_ids)
            if book:
                books.append(book)

        return books

    @staticmethod
    def _group_tracks(leaf_dir: Path, root: Path, tagged: "list[tuple[Path, object]]"):
        """
        Split a leaf directory's files into one or more logical audiobooks.

        Well-organized parts of the library put one episode per leaf directory
        (its files are genuinely chapters of the same story). But some
        collections dump every standalone episode's files directly into the
        top-level collection folder, or bundle several episodes' chapters
        together under one generic album tag. Both cases need to be split
        into separate audiobooks instead of becoming one giant fake album.
        """
        is_flat_collection = leaf_dir.parent == root

        if is_flat_collection and len(tagged) > 1:
            return [(("file", str(file)), [(file, tags)]) for file, tags in tagged]

        albums = {tags.album for _, tags in tagged}
        discs = {tags.disc for _, tags in tagged}

        if len(discs) > 1 and len(albums) <= 1:
            groups = {}
            for file, tags in tagged:
                groups.setdefault(("disc", tags.disc), []).append((file, tags))
            return list(groups.items())

        markers = {file: EPISODE_MARKER_RE.search(tags.title or "") for file, tags in tagged}
        distinct_markers = {m.group(0) for m in markers.values() if m}

        if len(distinct_markers) > 1:
            groups = {}
            for file, tags in tagged:
                key = markers[file].group(0) if markers[file] else tags.album
                groups.setdefault(("marker", key), []).append((file, tags))
            return list(groups.items())

        return [(("album", tagged[0][1].album), tagged)]

    @classmethod
    def _build(cls, leaf_dir: Path, collection: str, group_key, group, protected_ids: frozenset = frozenset()) -> Optional["AudioBook"]:
        tracks = [
            AudioTrack(album=tags.album, title=tags.title, track=tags.track, file=file, duration=tags.duration)
            for file, tags in group
        ]
        first_file, first_tags = group[0]

        kind, key = group_key
        if kind == "file":
            if is_generic_title(first_tags.title, collection):
                album_name = title_from_filename(first_file, collection)
            else:
                album_name = first_tags.title
            number_source = first_file.name
        elif kind == "disc":
            stripped_titles = {strip_teil_suffix(tags.title) for _, tags in group}
            if len(stripped_titles) == 1 and next(iter(stripped_titles)):
                album_name = next(iter(stripped_titles))
            else:
                base = first_tags.album or leaf_dir.name
                album_name = f"{base} (Teil {key})" if key is not None else base
            number_source = album_name
        elif kind == "marker":
            album_name = CHAPTER_PREFIX_RE.sub("", first_tags.title or "").strip() or leaf_dir.name
            season, episode = EPISODE_MARKER_RE.search(first_tags.title or "").groups() if EPISODE_MARKER_RE.search(
                first_tags.title or ""
            ) else (None, None)
            number_source = f"{int(season) * 100 + int(episode)}" if season and episode else leaf_dir.name
        else:
            # A single-file rip of a whole episode often carries the generic
            # series name in its album tag (e.g. "Die drei !!!") while the
            # actual episode title only lives in the track's title tag - in
            # that case the title is the more useful album name.
            number_source = leaf_dir.name
            if len(group) == 1 and not is_generic_title(first_tags.title, collection):
                album_name = first_tags.title
            else:
                base = first_tags.album or leaf_dir.name
                cd_match = CD_FOLDER_RE.match(leaf_dir.name)
                # "CD 01"/"CD 02" as separate sibling leaf dirs (rather than
                # mixed disc tags within one dir) all get the same album tag
                # - disambiguate them using the folder name, and take the
                # episode number from the parent folder instead.
                if cd_match and base != leaf_dir.name:
                    album_name = f"{base} (CD {int(cd_match.group(1))})"
                    number_source = leaf_dir.parent.name
                else:
                    album_name = base

        album_id = cls.path_hash(f"{leaf_dir}::{key}")
        cover_path = cls.cover_path_for(album_id)
        if album_id in protected_ids:
            # A cover the user deliberately set via "Cover hinzufügen/tauschen"
            # or "Cover erneut suchen" - never let a folder/embedded cover
            # (persist_cover() below writes unconditionally) silently
            # overwrite it on a rescan/restart.
            cover_path = cls.existing_cover(cover_path)
        else:
            # For a flat collection (kind="file") leaf_dir is the shared
            # collection folder, not a folder of this one episode - its
            # cover.jpg belongs to the collection (see
            # collection_cover_relative()), not to every episode in it.
            folder_cover_image = None if kind == "file" else cls.folder_cover(leaf_dir)
            cover_image = folder_cover_image or TinyTag.get(str(first_file), image=True).get_image()
            cover_path = cls.persist_cover(cover_path, cover_image) or cls.existing_cover(cover_path)

        return cls(
            id=album_id,
            album=album_name,
            album_no=first_tags.disc,
            artist=first_tags.artist,
            collection=collection,
            episode_number=extract_episode_number(number_source),
            cover=cover_path,
            group_kind=kind if kind in ("file", "disc", "marker") else "album",
            tracks=tracks,
        )

    @staticmethod
    def path_hash(path) -> str:
        return sha512(str(path).encode("utf-8")).hexdigest()

    @classmethod
    def cover_path_for(cls, id: str) -> Path:
        return cls.covers.joinpath(id)

    @staticmethod
    def folder_cover(directory: Path) -> Optional[bytes]:
        for entry in directory.iterdir():
            if entry.is_file() and entry.name.lower() in FOLDER_COVER_FILENAMES:
                return entry.read_bytes()
        return None

    @classmethod
    def collection_cover_relative(cls, root: Path, collection: str) -> Optional[Path]:
        """
        Look for a cover.jpg/.jpeg/.png placed directly in a collection's
        top-level folder (root/collection), for use as the cover of the
        collection as a whole (as opposed to any individual audiobook's
        cover, which is sourced from its own leaf directory or embedded
        tags - see folder_cover()/from_leaf_dir()).
        """
        collection_dir = root / collection
        if not collection_dir.is_dir():
            return None

        image = cls.folder_cover(collection_dir)
        if not image:
            return None

        cover_path = cls.cover_path_for(cls.path_hash(f"collection::{collection}"))
        persisted = cls.persist_cover(cover_path, image) or cls.existing_cover(cover_path)
        return persisted.relative_to(cls.covers) if persisted else None

    @staticmethod
    def existing_cover(path: Path) -> Optional[Path]:
        for ext in (".jpg", ".jpeg", ".png"):
            candidate = path.with_suffix(ext)
            if candidate.exists():
                return candidate
        return None

    @staticmethod
    def persist_cover(file: Path, image: Optional[bytes]) -> Optional[Path]:
        if not image:
            return

        image_stream = BytesIO(image)
        image_type = imghdr.what(image_stream)

        if not image_type:
            logger.error("Could not determine image type for file: %s", file)
            return

        file = file.with_suffix(f".{image_type}")
        with file.open("wb") as ch:
            ch.write(image)

        return file
