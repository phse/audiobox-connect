from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class Household:
    id: str
    name: str


@dataclass(frozen=True)
class Tonie:
    id: str
    household: Household
    name: str
    image: str
    chapter_count: int
    seconds_present: float
    seconds_remaining: float
    chapters: List[dict]


@dataclass(frozen=True)
class Toniebox:
    id: str
    household: Household
    name: str
    image: str
    online_state: str
    generation: str
    firmware_version: Optional[str]
    max_volume: Optional[int]
    max_headphone_volume: Optional[int]
    led_level: Optional[str]
    accelerometer_enabled: Optional[bool]
    tap_direction: Optional[str]


@dataclass(frozen=True)
class ContentTonie:
    id: str
    household: Household
    title: str
    image: str
    cover_url: Optional[str]
    description: Optional[str]
    series: Optional[str]
    genre: Optional[str]
    authors: List[str]
    seconds_present: float
    chapters: List[dict]


@dataclass(frozen=True)
class Me:
    email: str
