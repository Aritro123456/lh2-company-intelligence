"""Check Google Sheets access using a service account."""

import json
import os
import re

import gspread
from dotenv import load_dotenv


def sheet_id(url: str) -> str:
    match = re.fullmatch(
        r"https://docs\.google\.com/spreadsheets/d/([\w-]+)(?:[/?#].*)?", url.strip()
    )
    if not match:
        raise ValueError("Expected a Google Sheets link in SHEET_URL.")
    return match.group(1)


def mark_pending(sheet) -> int:
    rows = sheet.get("A:C")
    if not rows or rows[0] != ["company", "website", "status"]:
        raise ValueError("Set Companies!A1:C1 to company, website, status.")
    for number, row in enumerate(rows[1:], start=2):
        if len(row) >= 2 and row[0].strip() and row[1].strip() and not row[2:]:
            sheet.update_acell(f"C{number}", "pending")
            return number
    raise ValueError("Add a company and website with a blank status.")


def open_sheet():
    load_dotenv()
    url = os.getenv("SHEET_URL")
    key = sheet_id(url) if url else os.getenv("SHEET_ID")
    credentials = os.getenv("GOOGLE_CREDENTIALS_JSON")
    if not key:
        raise ValueError("Set SHEET_URL or SHEET_ID.")
    options = {"scopes": ["https://www.googleapis.com/auth/spreadsheets"]}
    if credentials:
        client = gspread.service_account_from_dict(json.loads(credentials), **options)
    else:
        client = gspread.service_account(filename="credentials.json", **options)
    client.set_timeout(15)
    return client.open_by_key(key).worksheet("Companies")


def pickup(sheet):
    rows = sheet.get("A:C", value_render_option="FORMULA")
    if not rows or rows[0] != ["company", "website", "status"]:
        raise ValueError("Set Companies!A1:C1 to company, website, status.")
    updates = []
    pending = []
    for number, row in enumerate(rows[1:], start=2):
        if len(row) < 2 or not all(cell.strip() for cell in row[:2]):
            continue
        status = row[2] if len(row) > 2 else ""
        if status == "":
            updates.append({"range": f"C{number}", "values": [["pending"]]})
        elif status != "pending":
            continue
        pending.append(tuple(cell.strip() for cell in row[:2]))
    if updates:
        sheet.batch_update(updates)
    return pending


def main():
    print(f"Updated Companies!C{mark_pending(open_sheet())} to pending.")


if __name__ == "__main__":
    main()

OUTPUT = ["fit", "confidence", "reasoning", "evidence", "follow_up_question"]


def sync_verdicts(sheet, db, pending):
    from app.database import load_evidence

    rows = sheet.get("A:M", value_render_option="FORMULA")
    if not rows or rows[0][:3] != ["company", "website", "status"]:
        raise ValueError("Unexpected Companies headers")
    if rows[0][3:8] != OUTPUT and any(any(row[3:8]) for row in rows):
        raise ValueError("Existing values in D:H need review")
    updates = []
    if rows[0][3:8] != OUTPUT:
        updates.append({"range": "D1:H1", "values": [OUTPUT]})
    fields = ["priority", "ai_need", "process", "solution"]
    if rows[0][8:] != ["business_source", *fields]:
        if any(any(row[8:]) for row in rows):
            raise ValueError("Existing values in I:M need review")
        updates.append({"range": "I1:M1", "values": [["business_source", *fields]]})
    count = 0
    for number, row in enumerate(rows[1:], 2):
        if len(row) < 3 or row[2] != "pending":
            continue
        key = (row[0].strip(), row[1].strip())
        if key not in pending or any(row[3:8]) or any(row[9:]):
            continue
        records = load_evidence(db, *key)
        verdict = records.get("verdict")
        if not verdict or "priority" not in verdict:
            continue
        evidence = "\n".join(
            f'{records[item["source"]]["url"]} — {item["quote"]}'
            for item in verdict["evidence"]
        )
        values = ["done", verdict["fit"], verdict["confidence"], verdict["reasoning"],
                  evidence, verdict["follow_up_question"]]
        updates.append({"range": f"C{number}:H{number}", "values": [values]})
        updates.append({"range": f"J{number}:M{number}", "values": [[verdict[k] for k in fields]]})
        count += 1
    if updates:
        sheet.batch_update(updates, value_input_option="RAW")
    return count
