"""Local-first FastAPI application."""
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from time import monotonic
from typing import Literal
from uuid import uuid4
import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .engine import MAX_BYTES, DocumentError, extract_pages, synthesize
from .retrieval import DocumentIndex

STATIC = Path(__file__).resolve().parent.parent / "static"
app = FastAPI(title="DocuMind AI", version="1.0.0", description="Page-aware PDF question answering.")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@dataclass
class Document:
    name: str
    pages: int
    index: DocumentIndex
    created: float

documents: OrderedDict[str, Document] = OrderedDict()
lock = RLock()
TTL = 3600
MAX_DOCUMENTS = 12

def prune():
    for key in list(documents):
        if monotonic() - documents[key].created > TTL:
            del documents[key]

def add_document(name: str, pages: list[str]) -> dict:
    doc = Document(name, len(pages), DocumentIndex(pages), monotonic())
    key = uuid4().hex
    with lock:
        prune()
        while len(documents) >= MAX_DOCUMENTS:
            documents.popitem(last=False)
        documents[key] = doc
    return {"id": key, "name": name, "pages": doc.pages, "chunks": len(doc.index.chunks)}

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")

@app.get("/api/status")
def status():
    return {"local_ai": bool(os.getenv("DOCUMIND_MODEL", "").strip()), "max_mb": MAX_BYTES // (1024 * 1024)}

@app.post("/api/documents")
async def upload(request: Request, filename: str = "document.pdf"):
    data = bytearray()
    async for part in request.stream():
        data.extend(part)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "The PDF exceeds the 12 MB size limit.")
    try:
        pages = await run_in_threadpool(extract_pages, bytes(data))
    except DocumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    safe_name = filename.replace("\\", "/").split("/")[-1][:160] or "document.pdf"
    return await run_in_threadpool(add_document, safe_name, pages)

@app.post("/api/demo")
def demo():
    return add_document("Demo · Northstar Project Brief", [
        "Northstar is a fictional renewable energy monitoring platform. The pilot is scheduled to begin on 15 March 2027. Its initial goal is to monitor energy generation at five sites. The platform collects readings every fifteen minutes.",
        "The project budget is 84,000 euros. Hardware accounts for 36,000 euros, software development for 32,000 euros, and deployment and training for 16,000 euros. Project success will be measured by data completeness and an availability target of 99.5 percent.",
        "The technical architecture uses a Python service, a PostgreSQL database and a browser dashboard. Sensors transmit readings through an encrypted message broker. The team will review data quality weekly and publish a monthly performance report."
    ])

class Question(BaseModel):
    document_id: str = Field(min_length=32, max_length=32)
    question: str = Field(min_length=2, max_length=800)
    mode: Literal["evidence", "local-ai"] = "evidence"

@app.post("/api/ask")
def ask(body: Question):
    question = body.question.strip()
    if len(question) < 2:
        raise HTTPException(422, "Enter a meaningful question.")
    with lock:
        prune()
        doc = documents.get(body.document_id)
    if doc is None:
        raise HTTPException(404, "Document expired. Upload it again.")
    hits = doc.index.search(question)
    answer, mode = synthesize(question, hits, body.mode)
    return {"answer": answer, "mode": mode, "sources": [
        {"page": chunk.page, "excerpt": chunk.text, "score": round(score, 3)}
        for chunk, score in hits
    ]}

@app.delete("/api/documents/{document_id}", status_code=204)
def delete(document_id: str):
    with lock:
        documents.pop(document_id, None)
