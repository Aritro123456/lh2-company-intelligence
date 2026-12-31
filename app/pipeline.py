"""Run one pass with a PostgreSQL lock shared across workers."""

from app.database import connect, initialize
from app.enrichment import business_sources, enrich
from app.judgment import judge_pending
from app.sheets import open_sheet, pickup, sync_verdicts


def run():
    with connect() as db:
        if not db.execute("SELECT pg_try_advisory_lock(214702)").fetchone()[0]:
            return {"status": "busy"}
        initialize(db)
        sheet = open_sheet()
        pending = list(dict.fromkeys(pickup(sheet)))
        enrich(pending, db, business_sources(sheet, pending))
        judge_pending(db, pending)
        synced = sync_verdicts(sheet, db, set(pending))
        return {"status": "finished", "companies": len(pending), "rows_synced": synced}
