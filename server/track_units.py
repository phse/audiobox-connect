"""
Units ("Teile") within one audiobook: groups of tracks that belong together.

Some releases split one audiobook into stories or days, each again split into
"(Teil 01)", "(Teil 02)", ... tracks - e.g. a triple episode
("I. Falscher Verdacht", "II. Gefahr im Paradies", ...) or an advent calendar
("1. Türchen - …", "Tag 02 - …", "Wintertraum in Gefahr (13. Schock am Morgen,
Teil 2)"). A unit is everything with the same title once "Teil n" and a trailing
"(…)" are removed.

Framing tracks - "Inhaltsangabe", "Intro", "Titelsong" in front, "Outro",
"Schlusssong" at the end - are no unit of their own: they go with the first or
last story. Without that an advent calendar's "(Inhaltsangabe)" and "(Outro)"
would form a bogus first unit, and an episode with a bonus "(Single-Version)"
would look like two stories.

Such releases often number the tracks per story (1, 2, 3 for each of them, no
disc tag), so sorting by track number alone interleaves the stories. When track
numbers repeat, tracks are therefore sorted by unit first (intros first, outros
last), then track number.
"""

import re
from os.path import commonprefix
from typing import Dict, List, Optional, Sequence

_TRAILING_PAREN = re.compile(r"\s*\([^()]*\)\s*$")
# "Wintertraum in Gefahr (13. Schock am Morgen, Teil 2)": the story sits inside the parentheses.
_PAREN_WITH_PART = re.compile(
    r"^(.*?)\s*\(([^()]*?)[\s,\-–:]+(?:teil|part|kapitel)\s*\d+\s*\)\s*$", re.IGNORECASE
)
_PART_LABEL = re.compile(r"\b((?:teil|part|kapitel)\s*\d+)\s*\)?\s*$", re.IGNORECASE)
_PAREN_CONTENT = re.compile(r"\(([^()]*)\)\s*$")
_TRAILING_PART = re.compile(r"[\s\-–:,_]*\b(?:teil|part|kapitel)\s*\d+\s*$", re.IGNORECASE)
_ROMAN = re.compile(r"\b([IVX]+)\.")
_DIGITS = re.compile(r"(\d+)")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10}

INTRO, STORY, OUTRO = 0, 1, 2
_INTRO_WORDS = ("inhaltsangabe", "intro", "titelsong", "titelmelodie", "titelmusik", "vorspann", "prolog")
_OUTRO_WORDS = (
    "outro", "schlusssong", "schlußsong", "schlussmusik", "schlußmusik",
    "abspann", "epilog", "single-version",
)

# Units only count when stories (units of 2+ tracks) make up most of the book - otherwise
# it is an album of songs that just happen to share a few titles.
MIN_STORY_SHARE = 0.5


def unit_key(title: str) -> str:
    inner = _PAREN_WITH_PART.match(title or "")
    if inner and inner.group(2).strip():
        base, story = inner.group(1).strip(), inner.group(2).strip()
        return f"{base}: {story}" if base else story
    key = _TRAILING_PAREN.sub("", title or "")
    key = _TRAILING_PART.sub("", key).strip()
    return key or (title or "")


def short_title(title: str) -> str:
    """How a track is listed below its unit: "Teil 2", "Inhaltsangabe" - or the full title."""
    title = title or ""
    part = _PART_LABEL.search(title)
    if part:
        return part.group(1)
    paren = _PAREN_CONTENT.search(title)
    inner = paren.group(1).strip() if paren else ""
    # "Inhaltsangabe (kurz)": the parentheses only qualify a framing track - keep its name.
    if not inner or (role(title) != STORY and role(inner) == STORY):
        return title
    return inner


def role(title: str) -> int:
    """INTRO / OUTRO for framing tracks ("… (Inhaltsangabe)", "Titelmelodie", "… (Outro)"), else STORY."""
    title = (title or "").strip()
    paren = _PAREN_CONTENT.search(title)
    candidates = [title.lower()]
    if paren:
        candidates.insert(0, paren.group(1).strip().lower())
    for text in candidates:
        if text.startswith(_INTRO_WORDS):
            return INTRO
        if text.startswith(_OUTRO_WORDS):
            return OUTRO
    return STORY


def _framing(tracks: Sequence) -> Dict[int, int]:
    """
    Role per track position - but a framing track whose title belongs to a story
    ("II. Gefahr im Paradies (Titelsong)", "I. … (Inhaltsangabe)") stays in that story.
    """
    story_keys = {unit_key(t.title) for t in tracks if role(t.title) == STORY}
    roles = {}
    for i, t in enumerate(tracks):
        kind = role(t.title)
        roles[i] = STORY if kind != STORY and unit_key(t.title) in story_keys else kind
    return roles


def _roman_to_int(numeral: str) -> int:
    total = 0
    for i, char in enumerate(numeral):
        value = _ROMAN_VALUES[char]
        following = _ROMAN_VALUES[numeral[i + 1]] if i + 1 < len(numeral) else 0
        total += -value if value < following else value
    return total


def _natural(text: str):
    """Sort key: numbers (also "IV." style roman numerals) by value, the rest case-insensitive."""
    text = _ROMAN.sub(lambda m: f"{_roman_to_int(m.group(1))}.", text)
    return [int(part) if part.isdigit() else part.lower() for part in _DIGITS.split(text)]


def sort_tracks(tracks: Sequence) -> List:
    """Tracks (with .track and .title) in playing order."""
    numbers = [t.track for t in tracks]
    if len(set(numbers)) == len(numbers):
        return sorted(tracks, key=lambda t: t.track or 0)
    roles = _framing(tracks)
    order = sorted(
        range(len(tracks)),
        key=lambda i: (
            roles[i],
            _natural(unit_key(tracks[i].title)),
            tracks[i].track or 0,
            # Titles may be missing (untagged files) - sort those as empty strings.
            _natural(tracks[i].title or ""),
        ),
    )
    return [tracks[i] for i in order]


def units(tracks: Sequence) -> List[Dict]:
    """
    [{"label", "indexes", "short_titles", "duration"}] for tracks already in playing
    order (index = position), or [] when the audiobook has no meaningful units (a
    single story, or a collection of single songs).
    """
    roles = _framing(tracks)
    groups: Dict[str, List[int]] = {}
    pending_intro: List[int] = []
    last_key: Optional[str] = None
    for index, track in enumerate(tracks):
        if roles[index] != STORY:
            # Intros wait for the next story, outros join the one before.
            if roles[index] == INTRO or last_key is None:
                pending_intro.append(index)
            else:
                groups[last_key].append(index)
            continue
        key = unit_key(track.title)
        members = groups.setdefault(key, [])
        members.extend(pending_intro)
        members.append(index)
        pending_intro = []
        last_key = key
    if last_key is not None:
        groups[last_key].extend(pending_intro)

    stories = [m for m in groups.values() if len(m) >= 2]
    if len(groups) < 2 or len(stories) < 2 or sum(map(len, stories)) < MIN_STORY_SHARE * len(tracks):
        return []

    # Drop what all unit titles share ("75 - Tatort Hollywood: "), cut back to a word boundary.
    keys = list(groups)
    prefix = commonprefix(keys)
    if prefix and not all(len(k) == len(prefix) or not k[len(prefix)].isalnum() for k in keys):
        prefix = prefix[: prefix.rfind(" ") + 1] if " " in prefix else ""
    result = []
    for key, members in groups.items():
        members = sorted(members)
        result.append(
            {
                "label": key[len(prefix):].strip(" -–:_,") or key,
                "indexes": members,
                "short_titles": [short_title(tracks[i].title) for i in members],
                "duration": sum(tracks[i].duration or 0 for i in members),
            }
        )
    return result


def next_selection(unit_list: List[Dict], last_upload: Optional[Sequence[int]]) -> Dict:
    """
    What to preselect for the next upload of a book with units: the unit after the
    last one in `last_upload` (track indexes of the book's most recent upload, None
    if it was never uploaded or uploaded as a whole), starting over after the last
    unit.

    Returns {"indexes": [...], "last_units": [labels of the units in last_upload]}.
    """
    start = 0
    last_units: List[str] = []
    if last_upload:
        uploaded = set(last_upload)
        covered = [i for i, unit in enumerate(unit_list) if uploaded & set(unit["indexes"])]
        last_units = [unit_list[i]["label"] for i in covered]
        if covered and covered[-1] + 1 < len(unit_list):
            start = covered[-1] + 1
    return {"indexes": list(unit_list[start]["indexes"]), "last_units": last_units}
