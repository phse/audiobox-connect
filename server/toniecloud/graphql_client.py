import logging
from typing import List

from models.tonie import ContentTonie, Household, Me, Tonie, Toniebox
from toniecloud.interface import TonieCloudReader
from toniecloud.session import TonieCloudSession

logger = logging.getLogger(__name__)

# One query pulls the whole household tree (tonieboxes, creative tonies and
# content tonies) at once - GraphQL nests all three straight under
# `households[]`, unlike the REST API where each needs its own request per
# household.
OVERVIEW_QUERY = """
query MyTonieOverview {
  me { email }
  households {
    id
    name
    tonieboxes {
      id
      name
      imageUrl
      generation
      firmwareVersion
      maxVolume
      maxHeadphoneVolume
      ledLevel
      accelerometerEnabled
      tapDirection
    }
    creativeTonies {
      id
      name
      imageUrl
      secondsPresent
      secondsRemaining
      chaptersPresent
      chapters { id title seconds transcoding }
    }
    contentTonies {
      id
      title
      imageUrl
      coverUrl
      description
      series { name }
      genre { title }
      authors { name }
      secondsPresent
    }
  }
}
"""

# households[].contentTonies[].chapters in OVERVIEW_QUERY above always comes
# back empty regardless of what's really on the tonie (a tonies.de API quirk,
# verified live) - only a request scoped to one household + one content
# tonie id actually returns its chapter list, hence this separate query used
# on demand when a content tonie's detail overlay opens.
CONTENT_TONIE_DETAIL_QUERY = """
query ContentTonieDetail($householdId: String, $contentTonieId: String) {
  households(id: $householdId) {
    contentTonies(id: $contentTonieId) {
      id
      title
      imageUrl
      coverUrl
      description
      series { name }
      genre { title }
      authors { name }
      secondsPresent
      chapters { title seconds }
    }
  }
}
"""


class GraphQLError(Exception):
    pass


class TonieCloudGraphQLReader(TonieCloudReader):
    """Read-only alternative to `toniecloud.client.TonieCloud`, backed by
    tonies.de's GraphQL endpoint instead of the REST API. tonies.de's public
    GraphQL schema exposes no mutations at all (`__schema { mutationType }`
    is null) - so this can only ever cover reads; writes still have to go
    through TonieCloud's REST-based TonieCloudWriter implementation."""

    def __init__(self, username: str, password: str) -> None:
        self.session = TonieCloudSession()
        self._username = username
        self._password = password
        self.session.acquire_token(username, password)

    @property
    def _auth_header(self):
        return {"Authorization": f"Bearer {self.session.token}"}

    def _query(self, query: str, variables: dict = None) -> dict:
        payload = {"query": query, "variables": variables or {}}
        response = self.session.post(self.session.GRAPHQL_URI, json=payload, headers=self._auth_header)

        if response.status_code == 401:
            logger.info("Access token expired or invalid, re-authenticating with tonies.de")
            self.session.acquire_token(self._username, self._password)
            response = self.session.post(self.session.GRAPHQL_URI, json=payload, headers=self._auth_header)

        if not response.ok:
            raise GraphQLError(f"GraphQL request failed: {response.status_code} {response.text}")

        body = response.json()
        if body.get("errors"):
            raise GraphQLError(f"GraphQL request returned errors: {body['errors']}")
        return body["data"]

    def _overview(self) -> dict:
        return self._query(OVERVIEW_QUERY)["households"]

    def me(self) -> Me:
        return Me(email=self._query("query { me { email } }")["me"]["email"])

    def households(self) -> List[Household]:
        return [Household(id=h["id"], name=h["name"]) for h in self._overview()]

    def creativetonies(self) -> List[Tonie]:
        tonies: List[Tonie] = []
        for h in self._overview():
            household = Household(id=h["id"], name=h["name"])
            for tonie in h["creativeTonies"]:
                tonies.append(
                    Tonie(
                        id=tonie["id"],
                        household=household,
                        name=tonie["name"],
                        image=tonie["imageUrl"],
                        chapter_count=tonie["chaptersPresent"],
                        seconds_present=tonie["secondsPresent"],
                        seconds_remaining=tonie["secondsRemaining"],
                        chapters=[
                            {
                                "id": chapter["id"],
                                "title": chapter["title"],
                                "seconds": chapter["seconds"],
                                "transcoding": chapter["transcoding"],
                            }
                            for chapter in tonie["chapters"]
                        ],
                    )
                )
        return tonies

    def tonieboxes(self) -> List[Toniebox]:
        boxes: List[Toniebox] = []
        for h in self._overview():
            household = Household(id=h["id"], name=h["name"])
            for box in h["tonieboxes"]:
                boxes.append(
                    Toniebox(
                        id=box["id"],
                        household=household,
                        name=box["name"],
                        image=box["imageUrl"],
                        # tonies.de's GraphQL schema has no field for a
                        # toniebox's online/offline status (verified via
                        # schema introspection) - only the REST API exposes
                        # it (as `onlineState`).
                        online_state="unknown",
                        generation=box["generation"],
                        firmware_version=box.get("firmwareVersion"),
                        max_volume=box.get("maxVolume"),
                        max_headphone_volume=box.get("maxHeadphoneVolume"),
                        led_level=box.get("ledLevel"),
                        accelerometer_enabled=box.get("accelerometerEnabled"),
                        tap_direction=box.get("tapDirection"),
                    )
                )
        return boxes

    @staticmethod
    def _content_tonie_from_body(body: dict, household: Household, chapters: List[dict]) -> ContentTonie:
        return ContentTonie(
            id=body["id"],
            household=household,
            title=body["title"],
            image=body["imageUrl"],
            cover_url=body.get("coverUrl"),
            description=body.get("description"),
            series=(body.get("series") or {}).get("name"),
            genre=(body.get("genre") or {}).get("title"),
            authors=[author["name"] for author in body.get("authors", [])],
            seconds_present=body["secondsPresent"],
            chapters=chapters,
        )

    def content_tonies(self) -> List[ContentTonie]:
        tonies: List[ContentTonie] = []
        for h in self._overview():
            household = Household(id=h["id"], name=h["name"])
            for tonie in h["contentTonies"]:
                # chapters always come back empty from this bulk query (see
                # CONTENT_TONIE_DETAIL_QUERY's docstring) - content_tonie_detail()
                # fetches the real list on demand.
                tonies.append(self._content_tonie_from_body(tonie, household, chapters=[]))
        return tonies

    def content_tonie_detail(self, content_tonie: ContentTonie) -> ContentTonie:
        data = self._query(
            CONTENT_TONIE_DETAIL_QUERY,
            variables={"householdId": content_tonie.household.id, "contentTonieId": content_tonie.id},
        )
        households = data["households"]
        if not households or not households[0]["contentTonies"]:
            raise GraphQLError(f"tonies.de returned no data for content tonie {content_tonie.id!r}")

        body = households[0]["contentTonies"][0]
        chapters = [
            {"title": chapter["title"], "seconds": chapter["seconds"]}
            for chapter in body.get("chapters", [])
        ]
        return self._content_tonie_from_body(body, content_tonie.household, chapters=chapters)
