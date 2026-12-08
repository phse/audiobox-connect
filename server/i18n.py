"""
Messages the app shows to users, in English and German. The frontend sends its
language (APP_LANG at build time) as Accept-Language; anything else gets English.
Technical errors (unknown ids, tonies.com responses) stay English.
"""
from typing import Optional

from flask import has_request_context, request

SUPPORTED = ("en", "de")

MESSAGES = {
    "rename_unsupported": {
        "en": "This audiobook shares a folder with other audiobooks and can't be renamed or moved.",
        "de": "Dieses Hörbuch teilt sich einen Ordner mit anderen Hörbüchern und kann nicht "
              "umbenannt oder verschoben werden.",
    },
    "target_exists": {"en": "The target already exists.", "de": "Ziel existiert bereits."},
    "collection_empty": {"en": "Collection must not be empty.", "de": "Sammlung darf nicht leer sein."},
    "unknown_collection": {"en": "Unknown collection.", "de": "Unbekannte Sammlung."},
    "name_empty": {"en": "Name must not be empty.", "de": "Name darf nicht leer sein."},
    "no_cover_found": {"en": "No cover found.", "de": "Kein Cover gefunden."},
    "cover_download_failed": {"en": "Downloading the cover failed.", "de": "Cover-Download fehlgeschlagen."},
    "no_tracks_selected": {"en": "No tracks selected.", "de": "Keine Titel ausgewählt."},
    "no_tracks_to_upload": {"en": "No tracks selected for upload.", "de": "Keine Titel zum Hochladen ausgewählt."},
    "tonie_or_book_gone": {
        "en": "The Tonie or the audiobook no longer exists.",
        "de": "Tonie oder Hörspiel gibt es nicht mehr.",
    },
    "no_history": {
        "en": "There is no history for this Tonie yet.",
        "de": "Für diesen Tonie gibt es noch keinen Verlauf.",
    },
    "last_episode": {
        "en": "“{title}” is the last episode of {collection}.",
        "de": "„{title}“ ist die letzte Folge von {collection}.",
    },
}


def request_lang() -> str:
    """Language of the current request, 'en' outside of a request."""
    if not has_request_context():
        return "en"
    return request.accept_languages.best_match(SUPPORTED) or "en"


def t(key: str, lang: Optional[str] = None, **params) -> str:
    lang = lang if lang in SUPPORTED else request_lang()
    text = MESSAGES[key].get(lang) or MESSAGES[key]["en"]
    return text.format(**params) if params else text
