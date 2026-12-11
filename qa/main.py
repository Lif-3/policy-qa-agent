"""HTTP API for the policy assistant.

  POST /ask     {"question": "..."} -> answer with checked citations, or a hand-off
  GET  /search  ?q=...                -> the sections retrieval found, with scores
  GET  /        small web page
"""
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .answer import get_answerer
from .schemas import Answer, Question

app = FastAPI(title="Policy Q&A Agent", version="1.0.0")
answerer = get_answerer()
STATIC = Path(__file__).parent / "static"


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True, "answerer": answerer.name, "sections": len(answerer.index.chunks)}


@app.post("/ask", response_model=Answer)
def ask(q: Question):
    t0 = time.perf_counter()
    try:
        out = answerer.ask(q.question)
    except Exception as exc:  # model or network failure: say so, don't guess
        raise HTTPException(502, f"Answering failed: {exc}") from exc
    out.latency_ms = int((time.perf_counter() - t0) * 1000)
    return out


@app.get("/search")
def search(q: str, k: int = 5):
    return [{"id": c.id, "doc": c.doc, "section": c.section, "score": s, "text": c.text} for c, s in answerer.index.search(q, k)]
