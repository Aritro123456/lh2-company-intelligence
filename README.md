# LH2 Company Intelligence

The dashboard at / shows searchable verdicts and source links. The app exposes `GET /health` without credentials. The poller reads Sheets and stores public evidence in PostgreSQL.

## Business problem

AI service providers spend time researching which companies might need AI, which processes could benefit, what to offer, whom to contact first and what to ask. The agent turns public business evidence into a ranked sales research list. A proposed solution is a hypothesis for discovery. Public evidence alone cannot establish buying intent.

## Local setup

Use Python 3.12 and PowerShell from the project root.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[test]"
.venv\Scripts\python -m pytest
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

## Docker

Stop the local server before using the same port.

```powershell
docker build -t lh2-intelligence .
docker run --rm -p 8000:8000 lh2-intelligence
```

Open [the health endpoint](http://localhost:8000/health) and expect `{"status":"ok"}`.

Keep credentials outside Git. For a configured container supply SHEET_URL, GOOGLE_CREDENTIALS_JSON, DATABASE_URL and OLLAMA_URL as runtime environment variables. Use a database and model address reachable from the container. Leave BROWSER_CHANNEL unset to use bundled Chromium.

## Google Sheets access check

Enable the Sheets API and share the spreadsheet with the service account client_email as Editor. Name the tab Companies and set A1:C1 to company, website, status. Add a company and website with an empty status. Paste the full sharing link into SHEET_URL in a local .env copied from .env.example. In PowerShell run

```powershell
$env:GOOGLE_CREDENTIALS_JSON = Get-Content -Raw -LiteralPath "C:\path\service-account.json"
.venv\Scripts\python -m app.sheets
```

The command writes pending to the first eligible row. Each run can update another row.

## Automatic pickup

Start one Uvicorn worker with SHEET_URL or SHEET_ID in .env and credentials.json in the project root or GOOGLE_CREDENTIALS_JSON in the environment. Set BROWSER_CHANNEL=chrome for installed Chrome or install Chromium with python -m playwright install chromium. Docker includes Chromium.

The app checks Companies at startup and every minute when idle. A long run can delay the next check. Blank statuses become pending. Playwright collects the homepage title, URL, excerpt and timestamp once per company and website in PostgreSQL. If the website is unavailable, verified Wikipedia evidence can support a low-confidence assessment. If neither source is available, the status becomes check website. Correct the website and clear the status to retry. A missing website shows add website and resumes automatically once supplied.
The second source is Wikipedia. The app checks the article title and links against the company name and domain. A missing match is recorded as null. Temporary API failures retry while a row remains pending. If Wikipedia is unavailable, a homepage alone can support an uncertain verdict.


## PostgreSQL

Set DATABASE_URL to a PostgreSQL connection string. The poller creates company_evidence automatically. Each company, website and source has one record. For local PostgreSQL, set POSTGRES_PASSWORD in the shell, then run docker run -d --name lh2-postgres -e POSTGRES_PASSWORD -e POSTGRES_DB=lh2 -p 127.0.0.1:55432:5432 -v lh2-pgdata:/var/lib/postgresql/data postgres:16-alpine. Set DATABASE_URL to postgresql://postgres:YOUR_PASSWORD@127.0.0.1:55432/lh2. Restart with docker start lh2-postgres. For deployment use a reachable PostgreSQL instance.

## Fit and judgment

Fit means a documented business problem could plausibly benefit from a specific AI service. The agent proposes a process, potential need, solution and outreach question. It uses uncertain for a hypothesis and not_fit for evidence against a useful opportunity.

Run ollama serve and install the model with ollama pull qwen2.5:3b. The poller asks the model for a fit call, confidence from 0 to 100, exact quotes, reasoning and a follow-up question. It verifies quotes against stored excerpts. A single generic source or missing operational evidence caps confidence at 40. A previously saved business page with a recognizable process can support an uncertain verdict up to 65. A fit needs evidence of a gap. A single-source fit is capped at 70. High priority requires fit, at least two cited sources and confidence of 75 or more. Medium priority requires operational evidence and confidence of at least 50 for a potential opportunity. Other leads are low priority. These conservative keyword checks can miss valid opportunities. Confidence is a model estimate.

Verified verdicts are saved in PostgreSQL under the verdict source. Failed judgments retry on the next poll. Set OLLAMA_URL to a reachable model server when deploying.

## Run and query

With PostgreSQL, Sheets and Ollama configured, start Uvicorn and open http://localhost:8000/docs. POST /run processes pending rows and reports how many were synced. A busy response means another poll or request holds the PostgreSQL lock. GET /results lists saved verdicts. Use GET /results?company=GitHub for an exact name match.

Add companies in A and B. Leave C through H empty. The dashboard refreshes every 15 seconds and shows AI needs, processes and proposed solutions, ranked by priority and confidence. The pipeline writes done, fit, confidence, reasoning, source URLs and quotes, and a follow-up question in one batch. Keep the output columns reserved for the app. A failed Sheet write can retry from PostgreSQL.

Set the GitHub repository variable APP_URL to the deployed HTTPS base URL. The scheduled workflow calls POST /run every 15 minutes. The running app also checks every minute.


## Architecture and tradeoffs

Google Sheets → Playwright (homepage) and Wikipedia → PostgreSQL → Ollama → PostgreSQL → Google Sheets.

FastAPI serves the dashboard and API. The scheduled workflow and the local poller share one pipeline. A PostgreSQL advisory lock prevents overlapping runs. A failed homepage leaves that company pending for retry while other companies continue. Completed rows are skipped, and identical company and website pairs reuse saved evidence and verdicts.

Playwright captures rendered content. Wikipedia offers independent context but often lacks operational details. PostgreSQL gives durable storage and unique keys. Local Qwen avoids paid API calls. For better judgments I would add independent industry reports and refresh old evidence on demand. The current cache uses exact company and website strings.

The demo deployment uses Docker Desktop and a temporary Cloudflare Quick Tunnel. It requires the host, Ollama, PostgreSQL and the tunnel to stay online. If the tunnel restarts, update APP_URL. The dashboard and run endpoint are public for reviewers. Use a dedicated Sheet with public company data only.
