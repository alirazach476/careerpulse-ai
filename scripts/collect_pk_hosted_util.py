"""HTML fragment -> plain text."""
import html

from ingestion.core.models import html_to_text


def TXT(s):  # noqa: N802
    return html_to_text(html.unescape(s or "")) or ""
