"""Registry of all monitored F1 sources.

Each source is a dict with:
  name        – human-readable label
  url         – homepage or feed URL
  feed_url    – RSS/Atom feed URL (None = scrape homepage)
  category    – official | journalism | technical | team | driver | specialist
  tags        – list of team/driver tags for filtering
"""

from __future__ import annotations
from typing import Optional


SOURCE_REGISTRY: list[dict] = [
    # ── Official ──────────────────────────────────────────────────────────────
    {
        "name": "Formula 1 Official",
        "url": "https://www.formula1.com/en/latest/all",
        "feed_url": "https://www.formula1.com/content/fom-website/en/latest/all.rss",
        "category": "official",
        "tags": ["f1"],
    },
    {
        "name": "FIA",
        "url": "https://www.fia.com/news",
        "feed_url": None,
        "category": "official",
        "tags": ["fia", "regulations"],
    },
    # ── Major Journalism ──────────────────────────────────────────────────────
    {
        "name": "Motorsport.com F1",
        "url": "https://www.motorsport.com/f1/news/",
        "feed_url": "https://www.motorsport.com/rss/f1/news/",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "Autosport F1",
        "url": "https://www.autosport.com/f1/",
        "feed_url": "https://www.autosport.com/rss/f1/news/",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "RaceFans",
        "url": "https://www.racefans.net",
        "feed_url": "https://www.racefans.net/feed/",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "The Race",
        "url": "https://the-race.com/formula-1/",
        "feed_url": "https://the-race.com/feed/",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "PlanetF1",
        "url": "https://www.planetf1.com",
        "feed_url": "https://www.planetf1.com/feed/",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "ESPN F1",
        "url": "https://www.espn.com/f1/",
        "feed_url": "https://www.espn.com/espn/rss/f1/news",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "BBC Sport F1",
        "url": "https://www.bbc.com/sport/formula1",
        "feed_url": "https://feeds.bbci.co.uk/sport/formula1/rss.xml",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "GP Blog",
        "url": "https://www.gpblog.com/en",
        "feed_url": "https://www.gpblog.com/en/rss.xml",
        "category": "journalism",
        "tags": ["f1"],
    },
    # ── Technical Analysis ────────────────────────────────────────────────────
    {
        "name": "ScarbsTech",
        "url": "https://scarbsf1.com",
        "feed_url": "https://scarbsf1.com/feed/",
        "category": "technical",
        "tags": ["technical", "upgrades"],
    },
    {
        "name": "WTF1",
        "url": "https://wtf1.com",
        "feed_url": "https://wtf1.com/feed/",
        "category": "technical",
        "tags": ["f1"],
    },
    {
        "name": "F1Technical",
        "url": "https://www.f1technical.net/news",
        "feed_url": "https://www.f1technical.net/rss/news.xml",
        "category": "technical",
        "tags": ["technical", "upgrades"],
    },
    {
        "name": "Crash.net F1",
        "url": "https://www.crash.net/f1",
        "feed_url": "https://www.crash.net/f1/news.rss",
        "category": "specialist",
        "tags": ["f1"],
    },
    {
        "name": "F1i.com",
        "url": "https://en.f1i.com",
        "feed_url": "https://en.f1i.com/feed",
        "category": "specialist",
        "tags": ["f1", "technical"],
    },
    {
        "name": "Pitpass",
        "url": "https://www.pitpass.com",
        "feed_url": "https://www.pitpass.com/fes_php/fes_rss.php",
        "category": "specialist",
        "tags": ["f1"],
    },
    {
        "name": "Motorsport Week",
        "url": "https://www.motorsportweek.com/category/formula-1/",
        "feed_url": "https://www.motorsportweek.com/category/formula-1/feed/",
        "category": "specialist",
        "tags": ["f1"],
    },
    # ── Team Official News ────────────────────────────────────────────────────
    {
        "name": "Mercedes AMG F1",
        "url": "https://www.mercedesamgf1.com/news",
        "feed_url": None,
        "category": "team",
        "tags": ["mercedes", "george_russell", "kimi_antonelli"],
    },
    {
        "name": "Scuderia Ferrari",
        "url": "https://www.ferrari.com/en-EN/formula1/news",
        "feed_url": None,
        "category": "team",
        "tags": ["ferrari", "charles_leclerc", "lewis_hamilton"],
    },
    {
        "name": "McLaren Racing",
        "url": "https://www.mclaren.com/racing/formula-1/news/",
        "feed_url": "https://www.mclaren.com/racing/formula-1/news/rss/",
        "category": "team",
        "tags": ["mclaren", "lando_norris", "oscar_piastri"],
    },
    {
        "name": "Red Bull Racing",
        "url": "https://www.redbullracing.com/news/",
        "feed_url": None,
        "category": "team",
        "tags": ["red_bull", "max_verstappen", "isack_hadjar"],
    },
    {
        "name": "Williams Racing",
        "url": "https://www.williamsf1.com/news",
        "feed_url": None,
        "category": "team",
        "tags": ["williams", "carlos_sainz", "alexander_albon"],
    },
    {
        "name": "Haas F1 Team",
        "url": "https://www.haasf1team.com/news",
        "feed_url": None,
        "category": "team",
        "tags": ["haas", "esteban_ocon", "oliver_bearman"],
    },
    {
        "name": "Aston Martin F1",
        "url": "https://www.astonmartinf1.com/en-GB/news",
        "feed_url": None,
        "category": "team",
        "tags": ["aston_martin", "fernando_alonso", "lance_stroll"],
    },
    {
        "name": "Alpine F1",
        "url": "https://www.alpinecars.com/en/formula-1/news",
        "feed_url": None,
        "category": "team",
        "tags": ["alpine", "pierre_gasly", "franco_colapinto"],
    },
    {
        "name": "Visa Cash App RB",
        "url": "https://www.visacashapprb.com/en/news",
        "feed_url": None,
        "category": "team",
        "tags": ["racing_bulls", "liam_lawson", "arvid_lindblad"],
    },
    {
        "name": "Sauber / Audi F1",
        "url": "https://www.stakef1team.com/en/news",
        "feed_url": None,
        "category": "team",
        "tags": ["audi", "nico_hulkenberg", "gabriel_bortoleto"],
    },
    {
        "name": "Cadillac F1",
        "url": "https://www.cadillacracing.com/news",
        "feed_url": None,
        "category": "team",
        "tags": ["cadillac", "sergio_perez", "valtteri_bottas"],
    },
    # ── Driver News (Google News RSS) ─────────────────────────────────────────
    {
        "name": "Max Verstappen News",
        "url": "https://news.google.com/rss/search?q=Max+Verstappen+F1&hl=en-US&gl=US&ceid=US:en",
        "feed_url": "https://news.google.com/rss/search?q=Max+Verstappen+F1&hl=en-US&gl=US&ceid=US:en",
        "category": "driver",
        "tags": ["max_verstappen", "red_bull"],
    },
    {
        "name": "Lewis Hamilton News",
        "url": "https://news.google.com/rss/search?q=Lewis+Hamilton+F1&hl=en-US&gl=US&ceid=US:en",
        "feed_url": "https://news.google.com/rss/search?q=Lewis+Hamilton+F1&hl=en-US&gl=US&ceid=US:en",
        "category": "driver",
        "tags": ["lewis_hamilton", "ferrari"],
    },
    {
        "name": "Lando Norris News",
        "url": "https://news.google.com/rss/search?q=Lando+Norris+F1&hl=en-US&gl=US&ceid=US:en",
        "feed_url": "https://news.google.com/rss/search?q=Lando+Norris+F1&hl=en-US&gl=US&ceid=US:en",
        "category": "driver",
        "tags": ["lando_norris", "mclaren"],
    },
    {
        "name": "Charles Leclerc News",
        "url": "https://news.google.com/rss/search?q=Charles+Leclerc+F1&hl=en-US&gl=US&ceid=US:en",
        "feed_url": "https://news.google.com/rss/search?q=Charles+Leclerc+F1&hl=en-US&gl=US&ceid=US:en",
        "category": "driver",
        "tags": ["charles_leclerc", "ferrari"],
    },
    {
        "name": "Carlos Sainz News",
        "url": "https://news.google.com/rss/search?q=Carlos+Sainz+F1&hl=en-US&gl=US&ceid=US:en",
        "feed_url": "https://news.google.com/rss/search?q=Carlos+Sainz+F1&hl=en-US&gl=US&ceid=US:en",
        "category": "driver",
        "tags": ["carlos_sainz", "williams"],
    },
    {
        "name": "Fernando Alonso News",
        "url": "https://news.google.com/rss/search?q=Fernando+Alonso+F1&hl=en-US&gl=US&ceid=US:en",
        "feed_url": "https://news.google.com/rss/search?q=Fernando+Alonso+F1&hl=en-US&gl=US&ceid=US:en",
        "category": "driver",
        "tags": ["fernando_alonso", "aston_martin"],
    },
]


def get_sources(category: str | None = None, tag: str | None = None) -> list[dict]:
    """Return sources filtered by category and/or tag."""
    sources = SOURCE_REGISTRY
    if category:
        sources = [s for s in sources if s["category"] == category]
    if tag:
        sources = [s for s in sources if tag in s["tags"]]
    return sources


def add_source(source: dict) -> None:
    """Append a new source to the registry at runtime."""
    required = {"name", "url", "category"}
    if not required.issubset(source.keys()):
        raise ValueError(f"Source must contain: {required}")
    source.setdefault("feed_url", None)
    source.setdefault("tags", [])
    SOURCE_REGISTRY.append(source)
