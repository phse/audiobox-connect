from abc import ABC, abstractmethod
from typing import List

from models.audio import AudioTrack
from models.tonie import ContentTonie, Household, Me, Tonie, Toniebox


class TonieCloudReader(ABC):
    """Read-only access to the toniecloud - households, tonieboxes and the
    tonies inside them. Implemented by both the REST client and the GraphQL
    client, so either can serve the app's read paths."""

    @abstractmethod
    def me(self) -> Me:
        ...

    @abstractmethod
    def households(self) -> List[Household]:
        ...

    @abstractmethod
    def creativetonies(self) -> List[Tonie]:
        ...

    @abstractmethod
    def tonieboxes(self) -> List[Toniebox]:
        ...

    @abstractmethod
    def content_tonies(self) -> List[ContentTonie]:
        ...

    @abstractmethod
    def content_tonie_detail(self, content_tonie: ContentTonie) -> ContentTonie:
        """Same shape as an entry from content_tonies(), but with `chapters`
        actually populated - the bulk household query content_tonies() uses
        returns an empty list for it regardless of what's really on the
        tonie, so the chapter list needs this dedicated per-item fetch."""
        ...


class TonieCloudWriter(ABC):
    """Write access to the toniecloud. The public GraphQL endpoint exposes no
    mutations at all (verified: `__schema { mutationType }` is null), so
    every writer implementation has to go through the REST API - there is no
    GraphQL alternative to swap in here."""

    @abstractmethod
    def upload_track(self, track: AudioTrack) -> dict:
        ...

    @abstractmethod
    def assign_chapters(self, tonie: Tonie, chapters: List[dict], append: bool = False) -> None:
        ...

    @abstractmethod
    def remove_chapter(self, tonie: Tonie, chapter_id: str) -> None:
        ...

    @abstractmethod
    def reorder_chapters(self, tonie: Tonie, chapter_ids: List[str]) -> None:
        ...

    @abstractmethod
    def rename_toniebox(self, toniebox: Toniebox, name: str) -> Toniebox:
        ...

    @abstractmethod
    def rename_household(self, household_id: str, name: str) -> Household:
        ...

    @abstractmethod
    def rename_creativetonie(self, tonie: Tonie, name: str) -> Tonie:
        ...
