#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# run_scraper.sh  –  Scrape India Today and filter the results in one shot
#
# Usage:
#   chmod +x run_scraper.sh
#   ./run_scraper.sh                       # scrape all sections, default filter
#   ./run_scraper.sh --sections india,world --min-words 100
# ─────────────────────────────────────────────────────────────────────────────

set -e

SECTIONS=""
MIN_WORDS=80

# ── Parse optional args ───────────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
  case $1 in
    --sections) SECTIONS="$2"; shift 2 ;;
    --min-words) MIN_WORDS="$2"; shift 2 ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done

echo "╔══════════════════════════════════════════╗"
echo "║   India Today Scrapy Pipeline             ║"
echo "╚══════════════════════════════════════════╝"
echo ""
echo "▶ Step 1/2 — Running Scrapy spider..."
scrapy crawl indiatoday
echo ""
echo "▶ Step 2/2 — Filtering & cleaning output..."
python filter_articles.py \
  --input  raw_articles.json \
  --output clean_articles.json \
  --min-words "$MIN_WORDS" \
  ${SECTIONS:+--sections "$SECTIONS"}

echo ""
echo "Done!  Two files are ready:"
echo "  📄 raw_articles.json   – raw Scrapy output"
echo "  ✅ clean_articles.json  – filtered, clean articles"