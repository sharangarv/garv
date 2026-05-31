import scrapy
from datetime import datetime


class IndiaTodaySpider(scrapy.Spider):
    name = "indiatoday"
    allowed_domains = ["indiatoday.in"]

    # Start from multiple sections for broader coverage
    start_urls = [
        "https://www.indiatoday.in/india",
        "https://www.indiatoday.in/world",
        "https://www.indiatoday.in/technology",
        "https://www.indiatoday.in/sports",
        "https://www.indiatoday.in/business",
    ]

    custom_settings = {
        "FEEDS": {
            "raw_articles.json": {
                "format": "json",
                "encoding": "utf8",
                "store_empty": False,
                "indent": 2,
                "overwrite": True,
            }
        },
        "DOWNLOAD_DELAY": 1.5,           # Polite crawling
        "RANDOMIZE_DOWNLOAD_DELAY": True,
        "CONCURRENT_REQUESTS": 4,
        "ROBOTSTXT_OBEY": True,
        "USER_AGENT": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        ),
        "LOG_LEVEL": "INFO",
    }

    def parse(self, response):
        """Parse section listing pages and follow article links."""
        # Article links on section pages
        article_links = response.css(
            "a[href*='/story/']::attr(href), "
            "a[href*='/news/']::attr(href)"
        ).getall()

        seen = set()
        for href in article_links:
            url = response.urljoin(href)
            if url not in seen:
                seen.add(url)
                yield response.follow(url, callback=self.parse_article)

        # Follow pagination (next page links)
        next_page = response.css("a.next::attr(href), a[rel='next']::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)

    def parse_article(self, response):
        """Extract structured data from an individual article page."""

        # ── Headline ────────────────────────────────────────────────────────
        headline = (
            response.css("h1.story-headline::text").get()
            or response.css("h1.article-title::text").get()
            or response.css("h1::text").get()
            or ""
        ).strip()

        # ── Sub-headline / description ───────────────────────────────────────
        description = (
            response.css("h2.story-kicker::text").get()
            or response.css("div.story-kicker::text").get()
            or response.css('meta[name="description"]::attr(content)').get()
            or ""
        ).strip()

        # ── Author ───────────────────────────────────────────────────────────
        author = (
            response.css("div.author-name a::text").get()
            or response.css("span.author-name::text").get()
            or response.css('meta[name="author"]::attr(content)').get()
            or ""
        ).strip()

        # ── Published date ───────────────────────────────────────────────────
        published_date = (
            response.css("span.date-format::text").get()
            or response.css("time::attr(datetime)").get()
            or response.css('meta[property="article:published_time"]::attr(content)').get()
            or ""
        ).strip()

        # ── Section / category ───────────────────────────────────────────────
        section = (
            response.css("div.breadcrumb a::text").getall()
            or response.css('meta[property="article:section"]::attr(content)').getall()
        )
        section = " > ".join([s.strip() for s in section if s.strip()])

        # ── Tags ─────────────────────────────────────────────────────────────
        tags = response.css(
            "div.story-tags a::text, ul.tags li a::text, span.tag::text"
        ).getall()
        tags = [t.strip() for t in tags if t.strip()]

        # ── Body text ────────────────────────────────────────────────────────
        # Grab all <p> inside the article content wrapper
        body_paragraphs = response.css(
            "div.story-details p::text, "
            "div.article-body p::text, "
            "div#story-content p::text, "
            "div.content-body p::text"
        ).getall()
        body_text = " ".join([p.strip() for p in body_paragraphs if p.strip()])

        # ── Images ───────────────────────────────────────────────────────────
        images = response.css(
            "div.story-details img::attr(src), "
            "div.article-body img::attr(src)"
        ).getall()
        images = [img for img in images if img.startswith("http")]

        # ── Yield only if we have a headline and some content ────────────────
        if headline and (body_text or description):
            yield {
                "url": response.url,
                "headline": headline,
                "description": description,
                "author": author,
                "published_date": published_date,
                "section": section,
                "tags": tags,
                "body_text": body_text,
                "images": images,
                "scraped_at": datetime.utcnow().isoformat() + "Z",
            }