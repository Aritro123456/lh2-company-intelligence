import logging
import os
from contextlib import asynccontextmanager
from threading import Event, Thread
from time import monotonic

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pathlib import Path

from app.pipeline import run

from app.database import connect, initialize, load_evidence


logger = logging.getLogger("uvicorn.error")


def poll(stop):
    while not stop.is_set():
        started = monotonic()
        try:
            logger.info("Pipeline %s", run())
        except Exception as error:
            logger.warning("Pipeline failed (%s)", type(error).__name__)
        stop.wait(max(0, 60 - (monotonic() - started)))


@asynccontextmanager
async def lifespan(app):
    load_dotenv()
    if not (os.getenv("SHEET_URL") or os.getenv("SHEET_ID")):
        yield
        return
    stop = Event()
    worker = Thread(target=poll, args=(stop,), daemon=True)
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join(timeout=5)


app = FastAPI(title="LH2 Company Intelligence", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}




@app.post("/run")
def trigger():
    try:
        return run()
    except Exception as error:
        logger.warning("Run failed (%s)", type(error).__name__)
        raise HTTPException(503, "Pipeline unavailable") from None


@app.get("/results")
def results(company: str | None = None):
    with connect() as db:
        initialize(db)
        rows = db.execute("""
            SELECT company, website, evidence FROM company_evidence
            WHERE source = 'verdict' AND (%s::text IS NULL OR company = %s)
            ORDER BY company, website
        """, (company, company))
        output = []
        for name, site, verdict in rows:
            sources = load_evidence(db, name, site)
            for citation in verdict["evidence"]:
                citation["url"] = sources[citation["source"]]["url"]
            output.append({"company": name, "website": site, "verdict": verdict})
        rank = {"high": 0, "medium": 1, "low": 2}
        return sorted(output, key=lambda row: (
            rank.get(row["verdict"].get("priority"), 3), -row["verdict"]["confidence"]
        ))


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard():
    return Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8")
