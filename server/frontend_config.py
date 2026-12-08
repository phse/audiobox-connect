"""Runtime settings for the built frontend (used by the Docker image).

The frontend build bakes in the app name, the language and the WebMCP parents
(deploy_nas.sh passes APP_NAME, APP_LANG and WEBMCP_PARENTS from deploy/.env).
A prebuilt Docker image cannot do that, so the backend rewrites index.html and
manifest.json when it serves them if the container sets the same variables:

  APP_NAME        name in the browser tab, navbar and installed PWA
  APP_LANG        'en' or 'de' (anything else falls back to 'en')
  WEBMCP_PARENTS  comma-separated origins allowed to embed the app and call its tools

Unset variables leave the built files as they are, so the SSH deploy keeps
working unchanged.
"""
import html
import json
import os
import re
from pathlib import Path
from typing import Optional

SUPPORTED_LANGS = ("en", "de")


def _setting(name: str) -> Optional[str]:
    value = os.environ.get(name)
    if value is None or not value.strip():
        return None
    return value.strip()


def app_lang() -> Optional[str]:
    value = _setting("APP_LANG")
    if value is None:
        return None
    value = value.lower()
    return value if value in SUPPORTED_LANGS else "en"


def render_index(path: Path) -> str:
    text = path.read_text(encoding="utf-8")

    name = _setting("APP_NAME")
    if name is not None:
        built = re.search(r"<title>(.*?)</title>", text, re.S)
        if built and built.group(1).strip():
            # The built name appears in the title, the noscript text and the navbar.
            text = text.replace(built.group(1).strip(), html.escape(name))

    lang = app_lang()
    if lang is not None:
        text = re.sub(r"<html\b[^>]*>", f'<html lang="{lang}">', text, count=1)

    parents = _setting("WEBMCP_PARENTS")
    if parents is not None:
        text = re.sub(
            r'<meta\s+name="?webmcp-parents"?\s+content=("[^"]*"|[^\s>]*)\s*/?>',
            f'<meta name="webmcp-parents" content="{html.escape(parents)}">',
            text,
            count=1,
        )
    return text


def render_manifest(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    name = _setting("APP_NAME")
    if name is None:
        return text
    manifest = json.loads(text)
    manifest["name"] = name
    manifest["short_name"] = name
    return json.dumps(manifest, ensure_ascii=False)
