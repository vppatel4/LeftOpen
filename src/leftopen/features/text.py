"""Turn a question's HTML body into plain text plus a few simple counts."""

import re
import warnings

from bs4 import BeautifulSoup, MarkupResemblesLocatorWarning

warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)

_SPACES = re.compile(r"\s+")


def html_stats(html: str) -> dict:
    """Plain text and structure counts from one HTML body."""
    soup = BeautifulSoup(html or "", "html.parser")
    n_code_blocks = len(soup.find_all("pre"))
    n_links = len(soup.find_all("a"))
    n_images = len(soup.find_all("img"))
    text = _SPACES.sub(" ", soup.get_text(" ")).strip()
    return {
        "text": text,
        "n_code_blocks": n_code_blocks,
        "n_links": n_links,
        "n_images": n_images,
    }


def clean_html(html: str) -> str:
    return html_stats(html)["text"]
