"""
filter_articles.py
──────────────────
Reads raw_articles.json produced by the Scrapy spider,
filters junk, normalises fields, and writes clean_articles.json.

Run:
    python filter_articles.py                         # defaults
    python filter_articles.py --input raw.json --output clean.json
    python filter_articles.py --min-words 100 --sections india,world
"""

import json
import re
import argparse
import sys
from datetime import datetime
from pathlib import Path
from html import unescape


# ── Junk patterns – non-greedy, sentence-scoped ─────────────────────────────
JUNK_PATTERNS = [
    r"ADVERTISEMENT\b",
    r"Also\s+Read\s*:[^\.\n]*[.\n]?",
    r"Follow us on \w+[^\.\n]*[.\n]?",
    r"Subscribe to[^\.\n]*newsletter[^\.\n]*[.\n]?",
    r"Click here to[^\.\n]*[.\n]?",
    r"CONTINUE\s+READING\b[^\.\n]*[.\n]?",
    r"Watch\s+Live\s+TV[^\.\n]*[.\n]?",
    r"Download\s+the\s+app[^\.\n]*[.\n]?",
    r"---\s*advertisement\s*---",
    r"Share\s+this\s+article[^\.\n]*[.\n]?",
    r"Updated:\s*\w+ \d+,[^\.\n]*[.\n]?",
    r"\bPRINT\b",
    r"\[.*?\]",                          # [Bracketed labels]
]
JUNK_RE = re.compile("|".join(JUNK_PATTERNS), re.IGNORECASE)
WHITESPACE_RE = re.compile(r"\s{2,}")


def clean_text(text: str) -> str:
    """Remove HTML entities, junk patterns, and collapse whitespace."""
    text = unescape(text)
    text = JUNK_RE.sub("", text)
    text = WHITESPACE_RE.sub(" ", text)
    return text.strip()


def word_count(text: str) -> int:
    return len(text.split()) if text else 0


def is_valid_url(url: str) -> bool:
    return url.startswith("https://www.indiatoday.in/")


def parse_date(raw: str) -> str:
    """Try to return an ISO date string; fall back to the raw value."""
    if not raw:
        return ""
    formats = [
        "%B %d, %Y",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(raw[:len(fmt)+2].strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return raw


def filter_articles(
    input_path: str,
    output_path: str,
    min_words: int = 80,
    sections_filter: list = None,
):
    raw_path = Path(input_path)
    if not raw_path.exists():
        sys.exit(f"[ERROR] Input file not found: {input_path}")

    with open(raw_path, encoding="utf-8") as f:
        raw_articles = json.load(f)

    print(f"[INFO] Loaded {len(raw_articles)} raw articles from {input_path}")

    cleaned = []
    stats = {
        "total": len(raw_articles),
        "kept": 0,
        "dropped_no_body": 0,
        "dropped_short": 0,
        "dropped_bad_url": 0,
        "dropped_duplicate": 0,
        "dropped_section": 0,
    }

    seen_urls = set()

    for article in raw_articles:
        url = (article.get("url") or "").strip()

        # 1. URL sanity check
        if not is_valid_url(url):
            stats["dropped_bad_url"] += 1
            continue

        # 2. Deduplication
        if url in seen_urls:
            stats["dropped_duplicate"] += 1
            continue
        seen_urls.add(url)

        # 3. Section filter
        if sections_filter:
            section_lower = (article.get("section") or "").lower()
            if not any(s.lower() in section_lower for s in sections_filter):
                stats["dropped_section"] += 1
                continue

        # 4. Clean text fields
        headline    = clean_text(article.get("headline", ""))
        description = clean_text(article.get("description", ""))
        body_text   = clean_text(article.get("body_text", ""))
        author      = clean_text(article.get("author", ""))
        section     = clean_text(article.get("section", ""))
        tags        = [clean_text(t) for t in article.get("tags", []) if t.strip()]

        # 5. Must have headline + body
        if not headline or not body_text:
            stats["dropped_no_body"] += 1
            continue

        # 6. Minimum word count
        wc = word_count(body_text)
        if wc < min_words:
            stats["dropped_short"] += 1
            continue

        # 7. Build clean record
        cleaned.append({
            "url": url,
            "headline": headline,
            "description": description,
            "author": author,
            "published_date": parse_date(article.get("published_date", "")),
            "section": section,
            "tags": tags,
            "body_text": body_text,
            "word_count": wc,
            "images": article.get("images", []),
            "scraped_at": article.get("scraped_at", ""),
        })
        stats["kept"] += 1

    # Write output
    out_path = Path(output_path)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, ensure_ascii=False, indent=2)

    # Summary
    print("\n" + "=" * 50)
    print("  FILTERING SUMMARY")
    print("=" * 50)
    print(f"  Total raw articles  : {stats['total']}")
    print(f"  Kept (clean)        : {stats['kept']}")
    print(f"  Dropped – bad URL   : {stats['dropped_bad_url']}")
    print(f"  Dropped – duplicate : {stats['dropped_duplicate']}")
    print(f"  Dropped – no body   : {stats['dropped_no_body']}")
    print(f"  Dropped – too short : {stats['dropped_short']}")
    print(f"  Dropped – section   : {stats['dropped_section']}")
    print("=" * 50)
    print(f"\n✅ Clean file saved → {out_path.resolve()}\n")
    return cleaned


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Filter and clean India Today scraped articles."
    )
    parser.add_argument("--input",  default="raw_articles.json")
    parser.add_argument("--output", default="clean_articles.json")
    parser.add_argument("--min-words", type=int, default=80)
    parser.add_argument("--sections", default="")
    args = parser.parse_args()

    sections = [s.strip() for s in args.sections.split(",") if s.strip()] or None
    filter_articles(
        input_path=args.input,
        output_path=args.output,
        min_words=args.min_words,
        sections_filter=sections,
    )