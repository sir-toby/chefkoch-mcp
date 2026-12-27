from __future__ import annotations

import re
from urllib.parse import urlsplit

from .client import ChefkochError

HOSTS = {"www.chefkoch.de", "chefkoch.de"}
RECIPE_PATH = re.compile(r"/rezepte/([0-9]+)(?:/.*)?")


def recipe_id(id_or_link: str) -> str:
    text = id_or_link.strip()
    if "/" not in text and "." not in text:
        return text
    found = _id_in_link(text if "://" in text else f"https://{text}")
    if found is None:
        raise ChefkochError(
            "Das ist kein Link auf ein öffentliches Chefkoch-Rezept. Erwartet wird "
            "https://www.chefkoch.de/rezepte/<id>/… oder die id des Rezepts."
        )
    return found


def _id_in_link(link: str) -> str | None:
    try:
        parts = urlsplit(link)
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or parts.hostname not in HOSTS:
        return None
    match = RECIPE_PATH.fullmatch(parts.path)
    return match.group(1) if match else None
