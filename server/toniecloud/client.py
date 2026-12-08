import enum
import logging
import mimetypes
from pathlib import Path
from typing import List

import requests

from models.audio import AudioTrack
from models.tonie import ContentTonie, Household, Me, Tonie, Toniebox
from toniecloud.interface import TonieCloudReader, TonieCloudWriter
from toniecloud.session import TonieCloudSession

logger = logging.getLogger(__name__)

MIME_TO_CONTENT_TYPE = {
    "audio/mp4a-latm": "audio/x-m4a",
}


class Verb(enum.Enum):
    GET = "GET"
    POST = "POST"


class TonieCloud(TonieCloudReader, TonieCloudWriter):
    def __init__(self, username: str, password: str) -> None:
        self.session = TonieCloudSession()

        self._username = username
        self._password = password

        self.session.acquire_token(username, password)

    @property
    def url(self):
        return self.session.URI

    @property
    def auth_header(self):
        return {"Authorization": f"Bearer {self.session.token}"}

    def _authed_request(self, method: str, url: str, **kwargs) -> requests.Response:
        headers = {**kwargs.pop("headers", {}), **self.auth_header}
        response = self.session.request(method, url, headers=headers, **kwargs)

        if response.status_code == 401:
            logger.info("Access token expired or invalid, re-authenticating with tonies.de")
            self.session.acquire_token(self._username, self._password)
            headers = {**headers, **self.auth_header}
            response = self.session.request(method, url, headers=headers, **kwargs)

        return response

    def me(self) -> Me:
        return Me(email=self._get("me")["email"])

    def households(self) -> List[Household]:
        return [Household(id=household["id"], name=household["name"]) for household in self._get("households")]

    @staticmethod
    def _toniebox_from_body(body: dict, household: Household) -> Toniebox:
        return Toniebox(
            id=body["id"],
            household=household,
            name=body["name"],
            image=body["imageUrl"],
            online_state=body["onlineState"],
            generation=body["generation"],
            firmware_version=body.get("firmwareVersion"),
            max_volume=body.get("maxVolume"),
            max_headphone_volume=body.get("maxHeadphoneVolume"),
            led_level=body.get("ledLevel"),
            accelerometer_enabled=body.get("accelerometerEnabled"),
            tap_direction=body.get("tapDirection"),
        )

    def tonieboxes(self) -> List[Toniebox]:
        boxes: List[Toniebox] = []
        for household in self.households():
            data = self._get(f"households/{household.id}/tonieboxes")
            for box in data:
                boxes.append(self._toniebox_from_body(box, household))
        return boxes

    def content_tonies(self) -> List[ContentTonie]:
        # tonies.de exposes content tonies only through the GraphQL API
        # (households[].contentTonies) - there is no REST equivalent.
        raise NotImplementedError(
            "Content Tonies sind über die REST-API von tonies.de nicht abrufbar - dafür GraphQL "
            "(TonieCloudGraphQLReader) verwenden."
        )

    def content_tonie_detail(self, content_tonie: ContentTonie) -> ContentTonie:
        raise NotImplementedError(
            "Content Tonies sind über die REST-API von tonies.de nicht abrufbar - dafür GraphQL "
            "(TonieCloudGraphQLReader) verwenden."
        )

    def rename_toniebox(self, toniebox: Toniebox, name: str) -> Toniebox:
        response = self._authed_request(
            "PATCH",
            f"{self.url}/households/{toniebox.household.id}/tonieboxes/{toniebox.id}",
            json={"name": name},
        )
        if not response.ok:
            raise UploadError(f"tonies.de rejected the toniebox rename: {response.status_code} {response.text}")

        return self._toniebox_from_body(response.json(), toniebox.household)

    @staticmethod
    def _tonie_from_body(body: dict, household: Household) -> Tonie:
        return Tonie(
            id=body["id"],
            household=household,
            name=body["name"],
            image=body["imageUrl"],
            chapter_count=body["chaptersPresent"],
            seconds_present=body["secondsPresent"],
            seconds_remaining=body["secondsRemaining"],
            chapters=[
                {
                    "id": chapter["id"],
                    "title": chapter["title"],
                    "seconds": chapter["seconds"],
                    # tonies.de transcodes an uploaded file asynchronously - right
                    # after upload "seconds" is still 0 until that finishes, so the
                    # frontend needs this flag to show "wird verarbeitet" instead of
                    # a bogus 0:00.
                    "transcoding": chapter.get("transcoding", False),
                }
                for chapter in body.get("chapters", [])
            ],
        )

    def creativetonies(self) -> List[Tonie]:
        tonies: List[Tonie] = []
        for household in self.households():
            url = f"households/{household.id}/creativetonies"
            data = self._get(url)
            for tonie in data:
                tonies.append(self._tonie_from_body(tonie, household))

        return tonies

    def rename_creativetonie(self, tonie: Tonie, name: str) -> Tonie:
        response = self._authed_request(
            "PATCH",
            f"{self.url}/households/{tonie.household.id}/creativetonies/{tonie.id}",
            json={"name": name},
        )
        if not response.ok:
            raise UploadError(f"tonies.de rejected the tonie rename: {response.status_code} {response.text}")

        return self._tonie_from_body(response.json(), tonie.household)

    def rename_household(self, household_id: str, name: str) -> Household:
        response = self._authed_request(
            "PATCH",
            f"{self.url}/households/{household_id}",
            json={"name": name},
        )
        if not response.ok:
            raise UploadError(f"tonies.de rejected the household rename: {response.status_code} {response.text}")

        body = response.json()
        return Household(id=body["id"], name=body["name"])

    def upload_track(self, track: AudioTrack) -> dict:
        """Upload a single track's audio file to tonies.de and return the chapter entry for it."""
        file_id = self._upload_file(track.file)
        return {"title": track.title, "file": file_id}

    def _raw_chapters(self, tonie: Tonie) -> List[dict]:
        """Current chapters of `tonie` straight from tonies.de, fetched fresh (not from the
        possibly-stale in-memory Tonie) so an append starts from what's really on the tonie."""
        for entry in self._get(f"households/{tonie.household.id}/creativetonies"):
            if entry["id"] == tonie.id:
                return entry.get("chapters", [])
        return []

    def assign_chapters(self, tonie: Tonie, chapters: List[dict], append: bool = False) -> None:
        """Replace a creative tonie's chapters with the given (already-uploaded) list, or -
        with append=True - add them after whatever chapters are already on the tonie."""
        if append:
            chapters = self._raw_chapters(tonie) + chapters

        response = self._authed_request(
            "PATCH",
            f"{self.url}/households/{tonie.household.id}/creativetonies/{tonie.id}",
            json={"chapters": chapters},
        )

        if not response.ok:
            raise UploadError(f"tonies.de rejected the chapter list: {response.status_code} {response.text}")

        body = response.json()
        logger.info("Assigned %d chapters to tonie %r", len(chapters), tonie.name)
        logger.debug("Transcoding errors: %r", body.get("transcodingErrors"))
        logger.debug("Seconds remaining on tonie %r: %r", tonie.name, body.get("secondsRemaining"))

    def remove_chapter(self, tonie: Tonie, chapter_id: str) -> None:
        """Remove a single chapter from a creative tonie, leaving the rest untouched."""
        remaining = [c for c in self._raw_chapters(tonie) if c["id"] != chapter_id]
        self.assign_chapters(tonie, remaining)

    def reorder_chapters(self, tonie: Tonie, chapter_ids: List[str]) -> None:
        """Reorder a creative tonie's chapters to match the given sequence of chapter ids.
        Ids that no longer exist on the tonie (e.g. a race with a concurrent delete) are
        silently skipped rather than failing the whole reorder."""
        by_id = {c["id"]: c for c in self._raw_chapters(tonie)}
        reordered = [by_id[cid] for cid in chapter_ids if cid in by_id]
        self.assign_chapters(tonie, reordered)

    def _upload_file(self, file: Path) -> str:
        response = self._authed_request("POST", f"{self.url}/file")
        if not response.ok:
            raise UploadError(f"Could not obtain an upload slot for {file.name}: {response.status_code} {response.text}")

        data = response.json()
        logger.debug("Response of POST /file: %r", data)

        payload = data["request"]["fields"]

        audio_mime_type = mimetypes.guess_type(file)
        logger.debug("Guessed MIME type %r for file %r", audio_mime_type, str(file))
        if audio_mime_type in MIME_TO_CONTENT_TYPE:
            files = {"file": (data["request"]["fields"]["key"], file.open("rb"), MIME_TO_CONTENT_TYPE[audio_mime_type])}
        else:
            files = {"file": (data["request"]["fields"]["key"], file.open("rb"))}

        response = self.session.post(data["request"]["url"], data=payload, files=files)
        if not response.ok:
            raise UploadError(f"Uploading {file.name} to tonies.de storage failed: {response.status_code} {response.text}")

        logger.debug("File location: %r, id: %r", response.headers["Location"], data["fileId"])
        return data["fileId"]

    def _get(self, path: str) -> dict:
        resp = self._authed_request("GET", f"{self.url}/{path}", data={})

        if not resp.ok:
            logger.error("HTTP request failed: %s %s", resp, resp.text)
            return {}

        return resp.json()


class UploadError(Exception):
    pass
