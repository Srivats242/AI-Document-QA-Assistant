"""Offline seeding for the public demo index. Never copies a local index."""

import argparse
import hashlib
from pathlib import Path
from uuid import uuid4

import pymupdf

from app_config import get_config
from document_processor import chunk_document
from pdf_extractor import extract_page_text

SAMPLE_FILENAME = "Fictional_Library_Service_Guide.pdf"
SAMPLE_PAGES = (
    "Fictional Maple Library - Sample Service Guide\n"
    "This is an illustrative document for the AI Document Q&A demo. "
    "It does not describe a real library.\n\n"
    "Opening hours: Monday through Friday, 9 AM to 6 PM; "
    "Saturday, 10 AM to 4 PM. The library is closed on Sunday.\n\n"
    "Membership is free. Members may borrow up to 8 books for 21 days. "
    "Books may be renewed once for an additional 14 days if nobody has reserved them.",
    "Fictional Maple Library - Sample Programs and Facilities\n"
    "The library offers a free digital skills workshop on the first Tuesday "
    "of every month. Registration is required and capacity is 20 attendees.\n\n"
    "Two quiet study rooms can be reserved for up to 2 hours per day. "
    "Printing costs 10 cents per black-and-white page and 25 cents per color page. "
    "Wi-Fi access is free for visitors.",
)


def sample_pdf_bytes():
    with pymupdf.open() as pdf:
        for text in SAMPLE_PAGES:
            page = pdf.new_page()
            remaining = page.insert_textbox(
                pymupdf.Rect(54, 54, 540, 720), text, fontsize=12
            )
            if remaining < 0:
                raise RuntimeError("Sample document does not fit its page")
        return pdf.tobytes(no_new_id=True)


def seed_pdf(data: bytes, filename: str, store):
    if len(data) > 10 * 1024 * 1024 or not data.startswith(b"%PDF-"):
        raise ValueError("Expected a PDF of at most 10 MB")
    file_hash = hashlib.sha256(data).hexdigest()
    existing = store.get_document_by_hash(file_hash)
    if existing is not None:
        return existing["document_id"], False

    with pymupdf.open(stream=data, filetype="pdf") as pdf:
        if pdf.needs_pass or len(pdf) > 100:
            raise ValueError("Demo PDFs must be unlocked and at most 100 pages")
        pages = [
            {"page_number": index + 1, "text": extract_page_text(page)}
            for index, page in enumerate(pdf)
        ]
    chunks = chunk_document(pages)
    if not chunks:
        raise ValueError("No extractable text found")

    document_id = str(uuid4())
    store.store_document(document_id, filename, chunks, file_hash=file_hash)
    return document_id, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--sample", action="store_true", help="Seed a fictional sample PDF")
    choice.add_argument("--public-pdf", nargs="+", type=Path, metavar="PDF")
    parser.add_argument(
        "--confirm-public", action="store_true",
        help="Confirm each selected PDF and its contents are approved for public access",
    )
    args = parser.parse_args()
    if args.public_pdf and not args.confirm_public:
        parser.error("--public-pdf requires --confirm-public")
    if get_config().environment != "production":
        parser.error("Seeding requires APP_ENV=production with a dedicated production index")

    # Only import the heavy embedding model after validation.
    import vector_store

    def report(data, name):
        document_id, created = seed_pdf(data, name, vector_store)
        print(f"{'Indexed' if created else 'Already indexed'}: {name} ({document_id})")

    if args.sample:
        report(sample_pdf_bytes(), SAMPLE_FILENAME)
    else:
        for path in args.public_pdf:
            with path.open("rb") as file:
                report(file.read(10 * 1024 * 1024 + 1), path.name)


if __name__ == "__main__":
    main()
