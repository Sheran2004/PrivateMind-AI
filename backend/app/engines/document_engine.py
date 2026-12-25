from io import BytesIO
from pathlib import Path
from pypdf import PdfReader


def extract_document(filename: str, content: bytes):
    extension = Path(filename).suffix.lower()

    if extension == ".pdf":
        reader = PdfReader(BytesIO(content))

        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported yet.")

        if len(reader.pages) > 100:
            raise ValueError("Maximum 100 PDF pages allowed.")

        pages = []

        for number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""

            if text.strip():
                pages.append({
                    "page": number,
                    "text": text
                })

        return pages

    if extension == ".txt":
        return [{
            "page": 1,
            "text": content.decode("utf-8")
        }]

    raise ValueError("Unsupported file format.")


def create_chunks(text: str, size=180, overlap=30):
    words = text.split()

    if not words:
        return []

    chunks = []
    start = 0

    while start < len(words):
        end = min(start + size, len(words))

        chunks.append(
            " ".join(words[start:end])
        )

        if end == len(words):
            break

        start += size - overlap

    return chunks