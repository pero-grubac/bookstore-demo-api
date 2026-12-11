"""Rules for free text visitors can write in the public demo.

With DEMO_MODE on, every free-text field (book titles and descriptions,
author names and bios, category names, a customer's name) must be short and
may not contain links, e-mail addresses, phone numbers, HTML or words from a
small blocklist (English and Serbian, Latin and Cyrillic). The rules are
pydantic validators, so a broken rule is a 422 naming the field.
"""

import re
import unicodedata
from functools import partial

from pydantic import AfterValidator

from app.core.config import settings

URL = re.compile(
    r"[a-z][a-z0-9+.-]*://"  # any scheme: http://, https://, ftp://
    r"|\bwww\."
    r"|\b[a-z0-9-]+\.(com|net|org|info|biz|io|co|me|app|dev|xyz|ru|rs|ba|hr"
    r"|de|uk|us|eu|ly|gg|tk|top|site|online|shop|link|click|to|cc|tv)\b",
    re.IGNORECASE,
)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
# Nine or more digits, optionally separated by spaces, dots, dashes, slashes
# or brackets, with an optional leading "+" (a year range like 1805-1812 has
# only eight).
PHONE = re.compile(r"\+?\d(?:[\s./()-]*\d){8,}")
HTML = re.compile(r"[<>]")

# Serbian Cyrillic to Latin, so one blocklist covers both scripts.
CYRILLIC = dict(
    zip(
        "абвгдђежзијклљмнњопрстћуфхцчџш",
        "a b v g d dj e z z i j k l lj m n nj o p r s t c u f h c c dz s".split(),
        strict=True,
    )
)
# Common character swaps used to dodge filters ("sh1t", "@ss").
LOOKALIKES = str.maketrans("013457@$", "oieastas")

# A token containing one of these anywhere is blocked.
BLOCK_ANYWHERE = (
    "fuck",
    "nigger",
    "nigga",
    "faggot",
    "jebem",
    "jebote",
    "jebati",
    "pizd",
    "kurac",
    "kurc",
    "kurv",
    "sranj",
    "govn",
)
# A token starting with one of these is blocked.
BLOCK_PREFIX = (
    "cunt",
    "shit",
    "bitch",
    "whore",
    "slut",
    "asshole",
    "pussy",
    "porn",
    "retard",
    "wank",
    "twat",
    "jeb",
    "drolj",
    "siptar",
)
# Only these exact tokens are blocked (they are parts of harmless words).
BLOCK_EXACT = {
    "picka",
    "picke",
    "picko",
    "picku",
    "debil",
    "debilu",
    "kreten",
    "kretenu",
    "balija",
    "kike",
    "spic",
    # Exact words only, so "Pedersen" passes; the bare first name "Peder" is
    # blocked too, a known false positive (it is also a Serbian slur).
    "peder",
    "pedera",
    "pederu",
    "pederi",
    "pedere",
    "pedercina",
}


def _normalize(text: str) -> str:
    """Lower case, Cyrillic to Latin, no diacritics (č→c, đ→dj), no lookalikes."""
    text = text.lower().replace("đ", "dj")
    text = "".join(CYRILLIC.get(char, char) for char in text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return text.translate(LOOKALIKES)


def _has_blocked_word(text: str) -> bool:
    for token in re.findall(r"[a-z]+", _normalize(text)):
        if (
            token in BLOCK_EXACT
            or token.startswith(BLOCK_PREFIX)
            or any(word in token for word in BLOCK_ANYWHERE)
        ):
            return True
    return False


def problems(text: str, max_length: int) -> str | None:
    """The first demo rule `text` breaks, or None."""
    if len(text) > max_length:
        return f"at most {max_length} characters in the demo"
    if HTML.search(text):
        return "HTML is not allowed in the demo"
    if EMAIL.search(text):
        return "e-mail addresses are not allowed in the demo"
    if URL.search(text):
        return "links are not allowed in the demo"
    if PHONE.search(text):
        return "phone numbers are not allowed in the demo"
    if _has_blocked_word(text):
        return "this wording is not allowed in the demo"
    return None


def _check(value: str, max_length: int) -> str:
    if settings.DEMO_MODE and (problem := problems(value, max_length)):
        raise ValueError(problem)
    return value


def DemoText(max_length: int) -> AfterValidator:  # noqa: N802  (reads as a type)
    """Validator for a free-text field: the demo rules, with this length limit."""
    return AfterValidator(partial(_check, max_length=max_length))
