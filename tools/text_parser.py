import re
import warnings
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
from config import CHUNK_SIZE, CHUNK_OVERLAP, MAX_FILING_BYTES
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

_ITEM_RE = re.compile(r"(?:^|\s)(ITEM\s+\d+[A-Za-z]?\.?\s)", re.IGNORECASE)

def _clean(text):
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)
    return re.sub(r"\s+", " ", text).strip()

def _chunk(text):
    chunks = []
    start = 0
    while start < len(text):
        end = start + CHUNK_SIZE
        if end >= len(text):
            piece = text[start:]
        else:
            split = text.rfind(". ", start + CHUNK_SIZE // 2, end)
            piece = text[start:end if split == -1 else split + 1]
        piece = piece.strip()
        if len(piece) > 50:
            chunks.append(piece)
        start = end - CHUNK_OVERLAP
    return chunks

def _extract_sections(text):
    matches = list(_ITEM_RE.finditer(text))
    if len(matches) < 3:
        return []

    result = []
    for idx, match in enumerate(matches):
        label = match.group(1).strip().lower().rstrip(".")
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        for piece in _chunk(text[match.start():end]):
            result.append({"text": piece, "section": label, "chunk_index": len(result)})
    return result

def parse_filing_html(file_path):
    print(f"[PARSER] {file_path.name} ({file_path.stat().st_size / 1_048_576:.1f} MB on disk, reading up to {MAX_FILING_BYTES / 1_048_576:.1f} MB)")
    with open(file_path, "rb") as fh:
        raw = fh.read(MAX_FILING_BYTES)

    soup = BeautifulSoup(raw.decode("utf-8", errors="replace"), "lxml")
    for tag in soup(["script", "style", "ix:header", "ix:hidden", "head"]):
        tag.decompose()

    full_text = _clean(soup.get_text(separator=" "))
    print(f"[PARSER] Extracted {len(full_text):,} characters of plain text")

    chunks = _extract_sections(full_text)
    if not chunks:
        print("[PARSER] Section detection failed, using uniform chunking")
        chunks = [{"text": piece, "section": "document", "chunk_index": i} for i, piece in enumerate(_chunk(full_text))]

    for i, c in enumerate(chunks):
        c["chunk_index"] = i

    print(f"[PARSER] Produced {len(chunks)} chunks")
    return chunks
