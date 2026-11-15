# Femicide Turkey Data Scraper

[![CI](https://github.com/EfekanSalman/femicide-turkey-data-scraper/actions/workflows/ci.yml/badge.svg)](https://github.com/EfekanSalman/femicide-turkey-data-scraper/actions/workflows/ci.yml)

Collects the femicide records published by [anitsayac.com](https://anitsayac.com/) (the
"Kadın Cinayetlerini Durduracağız Platformu" counter) and turns them into analysis-ready CSV files.

The pipeline has two independent steps, so the original Turkish data is never lost:

1. **Scrape** — one request per record, saved as raw Turkish values.
2. **Translate** — a repeatable, rule-based Turkish → English pass over the categorical columns.

## Installation

Requires Python 3.10+.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .            # add ".[dev]" for tests and linting
```

## Usage

```bash
# 1. Scrape every record (~15–20 min, resumable) -> femicide_in_turkey_raw.csv
femicide-scrape

# 2. Translate -> femicide_turkey_english.csv (also lists values it could not translate)
femicide-translate
```

Useful options for `femicide-scrape`:

| Option | Description |
| --- | --- |
| `-o, --output PATH` | Output CSV (default `femicide_in_turkey_raw.csv`) |
| `--limit N` | Fetch only N new records — handy for a first test run |
| `--workers N`, `--delay SEC` | Parallelism (default 3) and per-request delay (default 0.5 s) |
| `--no-resume` | Ignore an existing output file and start over |
| `--insecure` | Disable TLS verification (only if the site's certificate is broken) |

Interrupt with `Ctrl+C` at any time; progress is saved. Re-running resumes where it stopped and
retries rows that failed (they carry an `Error` value).

## Output columns

| Column | Meaning |
| --- | --- |
| `Name`, `Source_Link` | Victim name and the detail page it came from |
| `Date`, `Year` | Date as published; `Year` is derived from it (tolerates messy formats) |
| `Age` | `Reşit` (adult), `Reşit Değil` (minor), a number, or empty |
| `City`, `District` | Parsed from `İl/ilçe` |
| `Reason`, `Perpetrator`, `Method_of_Killing`, `Status`, `Protection_Order` | Free-text categories |
| `News_Source` | News link(s), multiple separated by ` \| ` |
| `Details_Raw` | First 500 characters of the page's field text, for context |
| `Error` | Present only when a page could not be fetched or parsed |

### Known data limitations

- **Older records are less complete.** `Age` is mostly empty before 2018, and `City` and `Status`
  before 2016 — the source pages simply do not contain those fields.
- Category fields are free text typed by many editors. The translator corrects common typos and
  compound values, but a long tail (mainly `Reason`) stays in Turkish; `femicide-translate` prints
  everything it left untouched. Extend the dictionaries in `femicide_scraper/translations.py`.
- A handful of source records are malformed (for example a news link typed into `Status`).

## Development

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest
```

Tests run offline against inline HTML fixtures. CI runs lint and tests on every push and pull request.

## Responsible use

These rows are real people who were killed. Cite the original source
([anitsayac.com](https://anitsayac.com/)), do not use the data to identify or contact families, and
keep the scraping gentle (the defaults are deliberately slow). Check the site's terms before
redistributing the data.

## License

MIT — see [LICENSE](LICENSE).
