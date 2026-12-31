"""Store public evidence in PostgreSQL."""

import os

import psycopg
from psycopg.types.json import Jsonb


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=10, autocommit=True)


def initialize(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS company_evidence (
            company text NOT NULL,
            website text NOT NULL,
            source text NOT NULL,
            evidence jsonb NOT NULL,
            PRIMARY KEY (company, website, source)
        )
    """)


def load_evidence(db, company, website):
    rows = db.execute(
        "SELECT source, evidence FROM company_evidence WHERE company = %s AND website = %s",
        (company, website),
    )
    return dict(rows)


def save_evidence(db, company, website, source, evidence):
    db.execute("""
        INSERT INTO company_evidence (company, website, source, evidence)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (company, website, source)
        DO UPDATE SET evidence = EXCLUDED.evidence
    """, (company, website, source, Jsonb(evidence)))
