"""Scrape femicide records from anitsayac.com into a raw (Turkish) CSV.

Translation is a separate step: see ``femicide_scraper.translate``.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .translations import tr_lower

BASE_URL = "https://anitsayac.com/"
DEFAULT_OUTPUT = "femicide_in_turkey_raw.csv"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
TIMEOUT = 15
AUTOSAVE_EVERY = 50

# Detail-page label (Turkish, as shown on details.aspx) -> output column.
# "İl/ilçe" holds "City" or "City/District" and is split in parse_detail_page.
FIELD_LABELS = {
    "Tarih": "Date",
    "Maktülün yaşı": "Age",
    "İl/ilçe": "Location",
    "Neden öldürüldü": "Reason",
    "Kim tarafından öldürüldü": "Perpetrator",
    "Korunma talebi": "Protection_Order",
    "Öldürülme şekli": "Method_of_Killing",
    "Failin durumu": "Status",
    "Kaynak": "News_Source",
}
# Columns whose value may span several lines (joined with " | ").
MULTI_LINE_COLUMNS = {"News_Source"}
_LABEL_RE = {tr_lower(k): v for k, v in FIELD_LABELS.items()}
_LINE_RE = re.compile(r"^(?P<label>[^:]{1,40}?)\s*:\s*(?P<value>.*)$")

log = logging.getLogger("anitsayac")


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def make_session(verify_ssl: bool = True) -> requests.Session:
    """Session with connection reuse and automatic retries on transient errors."""
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    session.verify = verify_ssl
    retry = Retry(
        total=4,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry, pool_maxsize=16)
    session.mount("https://", adapter)
    session.mount("http://", adapter)
    return session


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
def is_record_link(name: str, href: str) -> bool:
    """Victim records live at details.aspx?id=N; everything else is navigation."""
    return bool(name) and "details.aspx" in href.lower()


def fetch_links(session: requests.Session) -> list[dict]:
    """Collect unique record links from the home page."""
    log.info("Connecting to %s ...", BASE_URL)
    resp = session.get(BASE_URL, timeout=TIMEOUT)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.content, "html.parser")

    seen: set[str] = set()
    links: list[dict] = []
    for a in soup.find_all("a", href=True):
        name = a.get_text(strip=True)
        href = a["href"].strip()
        if not is_record_link(name, href):
            continue
        link = urljoin(BASE_URL, href)
        if link in seen:
            continue
        seen.add(link)
        links.append({"Name": name, "Source_Link": link})
    return links


def parse_detail_page(soup: BeautifulSoup) -> dict:
    """Extract labelled fields from a detail page.

    Works line by line: a field is recognised only when a line *starts* with its
    label followed by ':'. The value may be on the same line ("Yaşı: 25") or on
    the next line when the markup splits label and value.
    """
    lines = [ln for ln in soup.get_text(separator="\n", strip=True).split("\n") if ln]
    data: dict[str, str] = {}
    first_hit: int | None = None

    for i, line in enumerate(lines):
        m = _LINE_RE.match(line)
        if not m:
            continue
        column = _LABEL_RE.get(tr_lower(m.group("label")))
        if column is None or column in data:
            continue

        value = m.group("value").strip()
        if column in MULTI_LINE_COLUMNS:
            # e.g. several news links, one per line, until the next label.
            parts = [value] if value else []
            for nxt in lines[i + 1 :]:
                nm = _LINE_RE.match(nxt)
                if nm and tr_lower(nm.group("label")) in _LABEL_RE:
                    break
                parts.append(nxt.strip())
            value = " | ".join(parts)
        elif not value and i + 1 < len(lines):
            nxt = lines[i + 1]
            nm = _LINE_RE.match(nxt)
            if not (nm and tr_lower(nm.group("label")) in _LABEL_RE):
                value = nxt.strip()

        data[column] = value
        if first_hit is None:
            first_hit = i

    # "İl/ilçe" -> City / District
    location = data.pop("Location", "")
    if location:
        city, _, district = (part.strip() for part in location.partition("/"))
        data["City"] = city
        if district:
            data["District"] = district

    # Context snippet starting at the first recognised field (skips site menu).
    if first_hit is not None:
        data["Details_Raw"] = " | ".join(lines[first_hit:])[:500]
    return data


def scrape_detail(session: requests.Session, item: dict, delay: float) -> dict:
    """Fetch and parse one record; failures are recorded in 'Error', not raised."""
    row = dict(item)
    time.sleep(delay)
    try:
        resp = session.get(item["Source_Link"], timeout=TIMEOUT)
        resp.raise_for_status()
        row.update(parse_detail_page(BeautifulSoup(resp.content, "html.parser")))
        if "Date" not in row:
            row["Error"] = "No recognisable fields on page"
    except requests.RequestException as exc:
        row["Error"] = f"{type(exc).__name__}: {exc}"
    return row


# --------------------------------------------------------------------------- #
# Output
# --------------------------------------------------------------------------- #
_DATE_RE = re.compile(r"^\s*(\d{1,2})\s*[/.\-]\s*(\d{1,3})\s*[/.\-]\s*(\d{4})\s*$")


def parse_date(value) -> pd.Timestamp:
    """Parse DD/MM/YYYY tolerantly (dots, stray spaces, zero-padded month '010')."""
    m = _DATE_RE.match(value) if isinstance(value, str) else None
    if not m:
        return pd.NaT
    day, month, year = (int(g) for g in m.groups())
    try:
        return pd.Timestamp(year=year, month=month, day=day)
    except ValueError:
        return pd.NaT


def add_year(df: pd.DataFrame) -> pd.DataFrame:
    """Derive 'Year' from the detail-page date; unparseable dates stay empty."""
    if "Date" in df.columns:
        dates = pd.to_datetime(df["Date"].map(parse_date))
        df["Year"] = dates.dt.year.astype("Int64")
    return df


def save(rows: list[dict], path: Path) -> None:
    df = add_year(pd.DataFrame(rows))
    df.to_csv(path, index=False, encoding="utf-8-sig")


def load_existing(path: Path) -> list[dict]:
    """Rows from a previous run that succeeded (rows with errors are retried)."""
    if not path.exists():
        return []
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    if "Error" in df.columns:
        df = df[df["Error"] == ""]
    df = df.drop(columns=["Year"], errors="ignore")
    return [{k: v for k, v in r.items() if v != ""} for r in df.to_dict("records")]


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def scrape(args: argparse.Namespace) -> int:
    out = Path(args.output)
    session = make_session(verify_ssl=not args.insecure)

    try:
        links = fetch_links(session)
    except requests.RequestException as exc:
        log.error("Could not load home page: %s", exc)
        return 1

    rows = [] if args.no_resume else load_existing(out)
    done = {r["Source_Link"] for r in rows}
    todo = [it for it in links if it["Source_Link"] not in done]
    if args.limit:
        todo = todo[: args.limit]

    log.info("Found %d records (%d already saved, %d to fetch).", len(links), len(done), len(todo))
    log.info("Press Ctrl+C to stop; progress is saved.")

    completed = 0
    executor = ThreadPoolExecutor(max_workers=args.workers)
    try:
        futures = [executor.submit(scrape_detail, session, it, args.delay) for it in todo]
        for fut in as_completed(futures):
            row = fut.result()
            rows.append(row)
            completed += 1
            print(f"[{completed}/{len(todo)}] {row['Name']}".ljust(70), end="\r")
            if completed % AUTOSAVE_EVERY == 0:
                save(rows, out)
    except KeyboardInterrupt:
        print()
        log.warning("Interrupted by user; saving collected data...")
        executor.shutdown(wait=False, cancel_futures=True)
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
        if rows:
            save(rows, out)

    failed = sum(1 for r in rows if r.get("Error"))
    print()
    log.info(
        "Done: %d records saved to %s (%d with errors; re-run to retry them).",
        len(rows),
        out,
        failed,
    )
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-o", "--output", default=DEFAULT_OUTPUT, help="output CSV path")
    p.add_argument("--workers", type=int, default=3, help="parallel requests (default 3)")
    p.add_argument(
        "--delay", type=float, default=0.5, help="delay before each request, per worker, in seconds"
    )
    p.add_argument("--limit", type=int, default=0, help="only fetch N new records (for testing)")
    p.add_argument("--no-resume", action="store_true", help="ignore an existing output file")
    p.add_argument(
        "--insecure",
        action="store_true",
        help="disable TLS certificate verification (only if the site's cert is broken)",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if args.insecure:
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
        log.warning("TLS verification disabled.")
    return scrape(args)


if __name__ == "__main__":
    sys.exit(main())
