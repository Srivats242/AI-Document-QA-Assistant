import hashlib  
import os
from uuid import uuid4

import pymupdf
from fastapi import FastAPI, File, UploadFile, HTTPException
from pydantic import BaseModel, Field

from fastapi.middleware.cors import CORSMiddleware

from app_config import get_config
from demo_guard import DemoRateLimiter, PublicDemoMiddleware
from document_processor import chunk_document
from answer_generator import generate_answer
from answer_retrieval import ANSWER_SOURCE_LIMIT
from groq import APIConnectionError, APIStatusError, APITimeoutError, GroqError
from production_budget import ContextBudgetError, DEFAULT_MODEL, fit_answer_context
from pdf_extractor import extract_page_text

from vector_store import (
    store_document,
    search_document,
    list_documents,
    get_document_info,
    delete_document,
    search_all_documents,
    search_answer_context,
    get_document_by_hash,
    get_document_stats
)

config = get_config()
read_only_demo = config.environment == "production"

app = FastAPI(
    title="AI Document Q&A Assistant",
    description="Document processing and semantic search API",
    version="0.5.0",
    docs_url=None if read_only_demo else "/docs",
    redoc_url=None if read_only_demo else "/redoc",
    openapi_url=None if read_only_demo else "/openapi.json",
)


if read_only_demo:
    app.add_middleware(
        PublicDemoMiddleware,
        limiter=DemoRateLimiter(config.chroma_db_path / "demo_usage.sqlite3"),
    )

# CORS is outermost so browser clients receive readable quota errors.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(config.cors_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST"] if read_only_demo else ["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


MAX_FILE_SIZE = 10 * 1024 * 1024


class SearchRequest(BaseModel):
    document_id: str
    question: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)

class MultiSearchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=ANSWER_SOURCE_LIMIT, ge=1, le=ANSWER_SOURCE_LIMIT)


@app.get("/")
def home():
    return {"message": "AI Document Q&A Assistant is running!"}


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/capabilities")
def capabilities():
    return {"read_only_demo": read_only_demo}


@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported"
        )

    try:
        pdf_bytes = await file.read(MAX_FILE_SIZE + 1)

        if len(pdf_bytes) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="PDF exceeds the 10 MB limit"
            )

        if not pdf_bytes.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file"
            )

        # Generate a unique fingerprint for the PDF
        file_hash = hashlib.sha256(pdf_bytes).hexdigest()

        pages = []

        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as document:
            if document.needs_pass:
                raise HTTPException(
                    status_code=400,
                    detail="Password-protected PDFs are not supported"
                )

            # Check for duplicates before expensive text extraction and OCR.
            existing_document = get_document_by_hash(file_hash)

            if existing_document is not None:
                return {
                    "document_id": existing_document["document_id"],
                    "filename": existing_document["filename"],
                    "total_pages": len(document),
                    "total_chunks": existing_document["total_chunks"],
                    "duplicate": True,
                    "message": "Document already indexed"
                }

            for page_index, page in enumerate(document):
                extracted_text = extract_page_text(page)

                pages.append({
                    "page_number": page_index + 1,
                    "text": extracted_text
                })

        chunks = chunk_document(pages)

        if not chunks:
            raise HTTPException(
                status_code=422,
                detail="No extractable text found in PDF"
            )

        document_id = str(uuid4())

        stored_count = store_document(
            document_id,
            file.filename or "document.pdf",
            chunks,
            file_hash=file_hash
        )

        return {
            "document_id": document_id,
            "filename": file.filename,
            "total_pages": len(pages),
            "total_chunks": stored_count,
            "duplicate": False,
            "message": "Document processed and indexed"
        }

    except HTTPException:
        raise

    except (pymupdf.FileDataError, pymupdf.EmptyFileError):
        raise HTTPException(
            status_code=400,
            detail="Could not read the PDF"
        )

    finally:
        await file.close()


@app.get("/documents")
def get_documents():
    documents = list_documents()

    return {
        "count": len(documents),
        "documents": documents
    }


@app.get("/documents/{document_id}")
def get_document(document_id: str):
    document = get_document_info(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return document


@app.delete("/documents/{document_id}")
def remove_document(document_id: str):
    deleted_count = delete_document(document_id)

    if deleted_count is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    return {
        "document_id": document_id,
        "deleted_chunks": deleted_count,
        "message": "Document deleted successfully"
    }


@app.post("/search")
def search(request: SearchRequest):
    matches = search_document(
        document_id=request.document_id,
        question=request.question,
        limit=request.limit
    )

    if not matches:
        raise HTTPException(
            status_code=404,
            detail="No indexed passages found for this document"
        )

    return {
        "document_id": request.document_id,
        "question": request.question,
        "matches": matches
    }


@app.post("/search/all")
def search_across_documents(request: MultiSearchRequest):
    matches = search_all_documents(
        question=request.question,
        limit=request.limit
    )

    if not matches:
        raise HTTPException(
            status_code=404,
            detail="No indexed passages found"
        )

    return {
        "question": request.question,
        "total_matches": len(matches),
        "matches": matches
    }


@app.get("/stats")
def document_stats():
    return get_document_stats()


@app.post("/ask")
def ask_question(request: AskRequest):
    """Answer a question using passages from uploaded documents."""

    if not request.question.strip():
        raise HTTPException(
            status_code=422,
            detail="Question cannot be empty"
        )

    matches = search_answer_context(
        question=request.question,
        limit=request.limit
    )

    if not matches:
        raise HTTPException(
            status_code=404,
            detail="No indexed passages found"
        )

    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL)

    try:
        matches = fit_answer_context(request.question, matches, model)
    except ContextBudgetError as exc:
        raise HTTPException(
            status_code=422,
            detail="The question and document evidence are too long. Try a shorter question."
        ) from exc

    try:
        answer = generate_answer(
            question=request.question,
            matches=matches,
            model=model,
            production=True,
        )
    except APITimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="The AI service timed out. Please try again."
        ) from exc
    except APIConnectionError as exc:
        raise HTTPException(
            status_code=503,
            detail="The AI service is temporarily unavailable. Please try again."
        ) from exc
    except APIStatusError as exc:
        if exc.status_code == 429:
            retry_after = exc.response.headers.get("retry-after", "")
            headers = (
                {"Retry-After": retry_after}
                if retry_after.isascii() and retry_after.isdecimal()
                else None
            )
            raise HTTPException(
                status_code=429,
                detail="AI usage limit reached. Please try again later.",
                headers=headers,
            ) from exc
        if exc.status_code == 413:
            raise HTTPException(
                status_code=503,
                detail="The AI service cannot process this request within its limits. Try fewer sources or a shorter question."
            ) from exc
        raise HTTPException(
            status_code=502,
            detail="Unable to generate an AI answer"
        ) from exc
    except (GroqError, ValueError) as exc:
        print(
            f"AI generation error: {type(exc).__name__}, "
            f"HTTP status: {getattr(exc, 'status_code', 'N/A')}"
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to generate an AI answer"
        ) from exc

    sources = [
        {
            **match,
            "citation": f"[{index}]"
        }
        for index, match in enumerate(matches, start=1)
    ]

    return {
        "question": request.question,
        "answer": answer,
        "total_sources": len(sources),
        "sources": sources
    }

