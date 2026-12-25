import hashlib
import html
import re
import unicodedata

from bs4 import BeautifulSoup

_WHITESPACE_RE = re.compile(r"\s+")
_NON_WORD_RE = re.compile(r"[^\w\s]+", flags=re.UNICODE)


def clean_html_text(raw_text: str | None) -> str:
    """Làm sạch HTML, thẻ script/style, entity và chuẩn hóa khoảng trắng/Unicode."""
    if not raw_text:
        return ""

    decoded = html.unescape(raw_text)
    soup = BeautifulSoup(decoded, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    text = soup.get_text(separator=" ")
    text = unicodedata.normalize("NFKC", text)
    text = _WHITESPACE_RE.sub(" ", text).strip()
    return text


def compute_content_hash(title: str, content_clean: str = "") -> str:
    """Tạo SHA-256 hash chuẩn hóa để lọc trùng chính xác ở tầng 1."""
    combined = f"{title} {content_clean[:300]}".lower()
    combined = unicodedata.normalize("NFKC", combined)
    combined = _NON_WORD_RE.sub(" ", combined)
    combined = _WHITESPACE_RE.sub(" ", combined).strip()
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def build_embedding_text(
    title: str,
    content_clean: str = "",
    tags: list[str] | None = None,
    *,
    max_body_chars: int = 500,
) -> str:
    """Tạo chuỗi đầu vào ngắn gọn, giàu ngữ nghĩa cho model embedding."""
    parts = [title.strip()]
    if tags:
        clean_tags = [tag.strip() for tag in tags if tag and tag.strip()]
        if clean_tags:
            parts.append(f"Tags: {', '.join(clean_tags[:10])}")
    snippet = content_clean.strip()[:max_body_chars]
    if snippet:
        parts.append(snippet)
    return "\n".join(parts)
