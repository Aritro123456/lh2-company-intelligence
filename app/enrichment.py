"""Collect public evidence for pending companies."""

import logging
import os
import socket
import re

import requests
from datetime import datetime, timezone
from ipaddress import ip_address
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from app.database import load_evidence, save_evidence

logger = logging.getLogger("uvicorn.error")


def public_url(url):
    parts = urlsplit(url)
    if (parts.scheme not in ("https", "http") or not parts.hostname
            or parts.username or parts.password or parts.port not in (None, 80, 443)):
        return False
    addresses = socket.getaddrinfo(parts.hostname, None, type=socket.SOCK_STREAM)
    return all(ip_address(item[4][0]).is_global for item in addresses)


def filter_request(route):
    request = route.request
    if request.resource_type in ("image", "font", "media"):
        return route.abort()
    try:
        if public_url(request.url):
            return route.continue_()
    except (ValueError, OSError):
        pass
    route.abort()


def homepage(browser, website, business=False):
    url = website if "://" in website else "https://" + website
    if not public_url(url):
        raise ValueError("Expected a public website")
    page = browser.new_page(service_workers="block")
    try:
        page.route("**/*", filter_request)
        response = page.goto(url, wait_until="domcontentloaded", timeout=15000)
        if not response or not response.ok or not public_url(page.url):
            raise ValueError("Homepage unavailable")
        content = page.locator("main, [role=main]")
        body = (content.first if content.count() else page.locator("body")).inner_text(timeout=5000)
        if not body.strip():
            raise ValueError("Empty homepage")
        excerpt = " ".join(body.split())[:1200]
        if business:
            lines = [" ".join(line.split()) for line in body.splitlines()]
            relevant = [line for line in lines if len(line) > 60 and re.search(
                r"inventory|compliance|supply chain|servicing|fraud|underwriting|"
                r"automation|automating|fulfillment|customer service|manual|data entry",
                line, re.I,
            )]
            if not relevant:
                raise ValueError("No business evidence")
            excerpt = " ".join(relevant)[:2400]
        return {
            "url": page.url,
            "title": page.title(),
            "excerpt": excerpt,
            "collected_at": datetime.now(timezone.utc).isoformat(),
        }
    finally:
        page.context.close()


def wikipedia_query(**params):
    response = requests.get(
        "https://en.wikipedia.org/w/api.php",
        params={"action": "query", "format": "json", **params},
        headers={"User-Agent": "LH2CompanyResearch/1.0 (educational project)"},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["query"]


def domain(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


def wikipedia(company, website):
    host = domain(website if "://" in website else "https://" + website)
    candidates = wikipedia_query(list="search", srsearch=company, srlimit=5)["search"]
    for candidate in candidates:
        title = candidate["title"]
        if title.split(" (")[0].casefold() != company.casefold():
            continue
        pages = wikipedia_query(
            titles=title, prop="extracts|extlinks|info", inprop="url",
            exintro=1, explaintext=1, ellimit=100,
        )["pages"]
        article = next(iter(pages.values()))
        links = article.get("extlinks", [])
        if not any(domain(link["*"]) == host for link in links):
            continue
        return {
            "url": article["fullurl"],
            "title": title,
            "excerpt": article["extract"][:1200],
            "collected_at": datetime.now(timezone.utc).isoformat(),
        }
    return None


def business_sources(sheet, pending):
    rows = sheet.get("A:I", value_render_option="FORMULA")
    if not rows or rows[0][8:9] != ["business_source"]:
        return {}
    return {
        tuple(cell.strip() for cell in row[:2]): row[8].strip()
        for row in rows[1:] if len(row) > 8 and row[8].strip()
        and tuple(cell.strip() for cell in row[:2]) in pending
    }


def enrich(pending, db, business_pages=None):
    business_pages = business_pages or {}
    missing = []
    for company, website in pending:
        evidence = load_evidence(db, company, website)
        if "wikipedia" not in evidence:
            try:
                save_evidence(db, company, website, "wikipedia", wikipedia(company, website))
            except (requests.RequestException, KeyError, ValueError) as error:
                logger.warning("Wikipedia failed for %s (%s)", company, type(error).__name__)
        if "homepage" not in evidence:
            missing.append((company, website, "homepage", website))
        business_url = business_pages.get((company, website))
        if business_url and "business" not in evidence:
            missing.append((company, website, "business", business_url))
    if not missing:
        return
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL"))
        try:
            for company, website, source, url in missing:
                try:
                    result = homepage(browser, url, business=source == "business")
                except Exception as error:
                    logger.warning("Enrichment failed for %s (%s)", company, type(error).__name__)
                    continue
                save_evidence(db, company, website, source, result)
                logger.info("Collected %s evidence for %s", source, company)
        finally:
            browser.close()
