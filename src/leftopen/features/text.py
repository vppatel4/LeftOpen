"""Turn a question's body into plain text plus a few simple counts."""

import re
import warnings

from bs4 import BeautifulSoup, MarkupResemblesLocatorWarning, XMLParsedAsHTMLWarning
from markdown_it import MarkdownIt

# some bodies are just a pasted URL or an XML execution plan; parsing them as HTML is fine
warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

_SPACES = re.compile(r"\s+")

# Stack Exchange stores what the asker typed as Markdown (CommonMark). Bare URLs become
# links and raw HTML is allowed, like on the site.
_MD = MarkdownIt("commonmark", {"html": True, "linkify": True}).enable("linkify")


def render_markdown(markdown: str) -> str:
    """Original Markdown -> HTML, so the same HTML cleaning works for every body."""
    return _MD.render(markdown or "")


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
