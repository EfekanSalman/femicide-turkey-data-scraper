"""Translate the raw scraped CSV (Turkish) into an English CSV."""

from __future__ import annotations

import argparse
import sys

import pandas as pd

from .scraper import DEFAULT_OUTPUT
from .translations import translate_frame

DEFAULT_ENGLISH_OUTPUT = "femicide_turkey_english.csv"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-i", "--input", default=DEFAULT_OUTPUT)
    parser.add_argument("-o", "--output", default=DEFAULT_ENGLISH_OUTPUT)
    args = parser.parse_args(argv)

    try:
        df = pd.read_csv(args.input, dtype=str, keep_default_na=False, na_values=[""])
    except FileNotFoundError:
        print(
            f"Error: could not find {args.input}. Run anitsayac_scraper.py first.", file=sys.stderr
        )
        return 1

    translated, unmatched = translate_frame(df)
    translated.to_csv(args.output, index=False, encoding="utf-8-sig")
    print(f"Translated {len(translated)} rows -> {args.output}")

    for col, values in unmatched.items():
        print(
            f"  [{col}] {len(values)} untranslated value(s): {values[:15]}"
            f"{' ...' if len(values) > 15 else ''}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
