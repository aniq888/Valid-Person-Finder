"""
extractor.py
Extracts person names from search snippets and web pages.

Strategy (zero extra dependencies):
1. Structured patterns — explicit NAME+ROLE co-location phrases.
   e.g. "Tim Cook, Apple CEO" / "Apple CEO Tim Cook" / "Tim Cook is the CEO"
2. Fallback generic Title-Case regex with tight context-window scoring.
3. Wikipedia API oracle — fetches clean prose for the company and applies
   the same extraction, giving tier-4 (Wikipedia) credibility to results.
"""

import re
import logging
import requests
import urllib.parse
from bs4 import BeautifulSoup
from typing import Optional

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

PAGE_FETCH_TIMEOUT = 6  # seconds

# ──────────────────────────── Pattern library ────────────────────────────────

# Strict person-name segment: 2–4 capitalized tokens (allows middle initial)
# Non-capturing group for optional middle initial so group 1 is always the name.
# Each part: capital letter + at least 1 lowercase char (prevents junk like "By" or "Of")
_NAME_SEG = r"(?:[A-Z][a-z]{1,20})(?:\s[A-Z]\.)?(?:\s[A-Z][a-z]{1,25})+"

# Role keywords (non-capturing alternation)
_ROLE_WORD = (
    r"(?:ceo|cto|cfo|coo|cmo|ciso|chairman|chairwoman|"
    r"president|founder|co-founder|managing\s+director|"
    r"chief\s+executive(?:\s+officer)?|"
    r"chief\s+(?:financial|technology|operating|marketing|product|revenue)\s+officer)"
)

# Connective verbs (non-capturing)
_VERB = r"(?:is|was|serves?\s+as|became?|named|appointed|joined\s+as)"

# Use (?-i:...) around the name group to keep case-sensitive matching for the name
# even though the patterns are compiled with re.IGNORECASE (for role/verb parts).
_CS_NAME = rf"(?-i:(?P<name>{_NAME_SEG}))"

# Structured patterns — (?P<name>...) always contains the person's name.

# Pattern 1: "NAME, ROLE"  e.g. "Tim Cook, Apple CEO"
_P1 = re.compile(
    rf"{_CS_NAME}\s*,\s*(?:\w+\s+)?{_ROLE_WORD}\b",
    re.IGNORECASE,
)

# Pattern 2: "ROLE NAME"  e.g. "Apple CEO Tim Cook"
_P2 = re.compile(
    rf"\b{_ROLE_WORD}\s+{_CS_NAME}\b",
    re.IGNORECASE,
)

# Pattern 3: "NAME VERB (the) ROLE"  e.g. "Tim Cook is the CEO"
_P3 = re.compile(
    rf"{_CS_NAME}\s+{_VERB}\s+(?:the\s+)?{_ROLE_WORD}\b",
    re.IGNORECASE,
)

# Pattern 4: "NAME, ROLE of COMPANY"  e.g. "Tim Cook, CEO of Apple"
_P4 = re.compile(
    rf"{_CS_NAME}\s*,\s*{_ROLE_WORD}\s+of\s+\w",
    re.IGNORECASE,
)

STRUCTURED_PATTERNS = [_P1, _P2, _P3, _P4]

# Fallback: any Title-Case 2–3-word name
FALLBACK_NAME_RE = re.compile(
    r"\b([A-Z][a-z]{1,20}(?:\s[A-Z][a-z]{0,5}\.?)?(?:\s[A-Z][a-z]{1,25}))\b"
)

# ──────────────────────────── Filter word-lists ──────────────────────────────

STOP_NAMES = {
    "United States", "New York", "San Francisco", "Los Angeles", "North America",
    "South America", "Middle East", "Chief Executive", "Managing Director",
    "Vice President", "Executive Officer", "General Manager", "United Kingdom",
    "New Zealand", "Hong Kong", "Silicon Valley", "Annual Report", "Press Release",
    "About Us", "Board Directors",
}

NOT_FIRST_NAME = {
    "Replacing", "Following", "Leading", "Managing", "Serving", "Running",
    "Joining", "Building", "Growing", "Driving", "Helping", "Bringing",
    "Working", "Including", "Providing", "Creating", "Making", "Taking",
    "Using", "Having", "Being", "Becoming", "Doing", "Going", "Coming",
    "Getting", "Saying", "Looking", "Seeing", "Thinking", "Knowing",
    "Reporting", "Overseeing", "Announcing", "Launching", "Expanding",
    "Meet", "Watch", "Read", "Know", "Hear", "Learn", "Discover", "Explore",
    "See", "Check", "Find", "Get", "Try", "Buy", "View", "Visit", "Follow",
    "Current", "Former", "Previous", "Future", "Next", "New", "Recent",
    "Senior", "Junior", "Global", "International", "National", "Regional",
    "Executive", "General", "Chief", "Vice", "Deputy", "Associate",
    "Corporate", "Strategic", "Digital", "Financial", "Technical", "Commercial",
    "Key", "Top", "High", "Core", "Main", "Best", "Other", "Major", "Primary",
    "Important", "Notable", "Prominent", "Respected", "Renowned",
    "After", "Before", "During", "While", "Since", "Until", "Despite",
    "Through", "Around", "About", "According", "Based", "Founded",
    "Listed", "Named", "Appointed", "Promoted", "Hired", "Acquired",
    "Chief", "Officer", "Director", "Manager", "President", "Chairman",
    "Partner", "Analyst", "Advisor", "Investor", "Entrepreneur",
    # common words that start sentences but are not names
    "He", "She", "They", "We", "In", "On", "At", "The", "An", "As",
    "Its", "His", "Her", "Our", "By", "To", "Of",
}

NOT_LAST_NAME = {
    "executive", "officer", "director", "manager", "president", "chairman",
    "partner", "analyst", "advisor", "investor", "entrepreneur", "consultant",
    "founder", "co-founder", "ceo", "cfo", "cto", "coo", "cmo", "vp",
    "official", "spokesperson", "representative", "employee", "staff",
    "inc", "ltd", "llc", "corp", "group", "team", "board",
}

FORMER_INDICATORS = re.compile(
    r"\b(?:former|ex-|late|previous|previously|retired|passed away|died"
    r"|served as|stepped down|resigned|succeeded by|replaced by)\b",
    re.IGNORECASE,
)

SOURCE_TIERS = {
    "linkedin.com": 5,
    "wikipedia.org": 4,
    "crunchbase.com": 4,
    "bloomberg.com": 4,
    "reuters.com": 4,
    "forbes.com": 3,
    "techcrunch.com": 3,
    "businessinsider.com": 3,
    "ft.com": 3,
    "wsj.com": 3,
    "cnbc.com": 3,
}

OFFICIAL_URL_PATTERNS = re.compile(
    r"/(?:leadership|team|about|management|executive|profile|ceo|founder|director)/",
    re.IGNORECASE,
)


# ──────────────────────────── Source tier ────────────────────────────────────

def get_source_tier(url: str) -> int:
    url_lower = url.lower()
    matched = next((t for d, t in SOURCE_TIERS.items() if d in url_lower), 0)

    # Personal LinkedIn profiles (/in/ or /pub/) are employee pages,
    # NOT the company's own page — demote them heavily.
    if "linkedin.com" in url_lower and ("/in/" in url_lower or "/pub/" in url_lower):
        matched = 2

    if OFFICIAL_URL_PATTERNS.search(url_lower):
        return max(matched, 4)
    return matched if matched > 0 else 1


# ─────────────────────────── Alias helpers ───────────────────────────────────

def _get_aliases(designation: str) -> list[str]:
    d = designation.lower()
    aliases = {
        "ceo": ["chief executive officer", "chief executive"],
        "cfo": ["chief financial officer"],
        "cto": ["chief technology officer"],
        "coo": ["chief operating officer"],
        "cmo": ["chief marketing officer"],
        "md": ["managing director"],
        "vp": ["vice president"],
        "founder": ["co-founder"],
        "co-founder": ["founder"],
    }
    for key, vals in aliases.items():
        if key in d:
            return vals
    return []


# ──────────────────────────── Name validation ────────────────────────────────

def _is_valid_name(name: str, company: str) -> bool:
    """Return True if the candidate string looks like a real person's name."""
    parts = name.strip().split()
    if len(parts) < 2:
        return False
    if name in STOP_NAMES:
        return False
    if parts[0] in NOT_FIRST_NAME:
        return False
    if parts[-1].lower() in NOT_LAST_NAME:
        return False
    # Reject if any word matches the company name
    company_words = {w.lower() for w in company.split() if len(w) > 2}
    name_tokens = {w.lower() for w in parts}
    if company_words & name_tokens:
        return False
    # Reject if name is suspiciously long (>4 tokens = likely a phrase)
    if len(parts) > 4:
        return False
    return True


# ──────────────────────────── Core extraction ────────────────────────────────

def extract_candidates_from_text(
    text: str, company: str, designation: str
) -> list[dict]:
    """
    Two-pass extraction:
      Pass 1 — structured "NAME + ROLE" patterns → high confidence (score 5)
      Pass 2 — fallback Title-Case regex with context-window scoring (score 2–5)
    """
    company_lower = company.lower()
    designation_lower = designation.lower()
    desig_aliases = _get_aliases(designation)
    seen: set[str] = set()
    candidates: list[dict] = []

    def _context_window(start_char: int, end_char: int):
        s = max(0, start_char - 250)
        e = min(len(text), end_char + 250)
        return text[s:e]

    def _add_candidate(name: str, window: str, base_score: int):
        key = name.lower()
        if key in seen:
            return
        if not _is_valid_name(name, company):
            return
        w_lower = window.lower()
        company_hit = company_lower in w_lower
        desig_hit = designation_lower in w_lower or any(a in w_lower for a in desig_aliases)
        if not (company_hit or desig_hit):
            return
        is_former = bool(FORMER_INDICATORS.search(window))
        score = max(0, base_score - (3 if is_former else 0))
        seen.add(key)
        candidates.append({
            "name": name,
            "context_score": score,
            "is_former": is_former,
            "window": window[:300],
        })

    # ── Pass 1: structured patterns ──
    for pattern in STRUCTURED_PATTERNS:
        for m in pattern.finditer(text):
            try:
                raw = m.group("name").strip()
            except IndexError:
                continue
            if not raw:
                continue
            window = _context_window(m.start(), m.end())
            _add_candidate(raw, window, base_score=5)

    # ── Pass 2: fallback generic regex ──
    for m in FALLBACK_NAME_RE.finditer(text):
        raw = m.group(1).strip()
        window = _context_window(m.start(), m.end())
        w_lower = window.lower()
        company_hit = company_lower in w_lower
        desig_hit = designation_lower in w_lower or any(a in w_lower for a in desig_aliases)
        if not (company_hit or desig_hit):
            continue

        score = 0
        if company_hit:
            score += 2
        if desig_hit:
            score += 2
        if company_hit and desig_hit:
            score += 1
        is_former = bool(FORMER_INDICATORS.search(window))
        if is_former:
            score = max(0, score - 3)

        key = raw.lower()
        if key in seen:
            continue
        if not _is_valid_name(raw, company):
            continue
        seen.add(key)
        candidates.append({
            "name": raw,
            "context_score": score,
            "is_former": is_former,
            "window": window[:300],
        })

    return candidates


# ─────────────────────────── Wikipedia oracle ────────────────────────────────

def _fetch_wikipedia_extract(company: str) -> Optional[str]:
    """Fetch the Wikipedia article extract for a company (plain text)."""
    try:
        params = {
            "action": "query",
            "prop": "extracts",
            "exintro": True,
            "explaintext": True,
            "redirects": True,
            "titles": company,
            "format": "json",
        }
        url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
        resp = requests.get(url, headers=HEADERS, timeout=5)
        resp.raise_for_status()
        pages = resp.json().get("query", {}).get("pages", {})
        for page in pages.values():
            if str(page.get("pageid", "-1")) == "-1":
                continue
            extract = page.get("extract", "")
            if extract:
                return extract[:3000]
    except Exception as e:
        logger.warning(f"Wikipedia fetch failed for '{company}': {e}")
    return None


def extract_from_wikipedia(company: str, designation: str) -> list[dict]:
    """
    Use Wikipedia as a high-confidence oracle for well-known companies.
    Returns candidates with source_tier=4.
    """
    text = _fetch_wikipedia_extract(company)
    if not text:
        return []
    wiki_url = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(company)}"
    tier = 4
    return [
        {
            "name": c["name"],
            "source_url": wiki_url,
            "source_tier": tier,
            "context_score": c["context_score"],
            "is_former": c["is_former"],
            "snippet": c["window"],
        }
        for c in extract_candidates_from_text(text, company, designation)
    ]


# ──────────────────────────── Page fetching ──────────────────────────────────

def fetch_page_text(url: str) -> Optional[str]:
    """Fetch a webpage and return its cleaned text content."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=PAGE_FETCH_TIMEOUT)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return soup.get_text(separator=" ", strip=True)[:10000]
    except Exception as e:
        logger.warning(f"Failed to fetch {url}: {e}")
        return None


# ────────────────────── Snippet / page extraction ────────────────────────────

def extract_from_snippets(results: list[dict], company: str, designation: str) -> list[dict]:
    """Extract name candidates from DuckDuckGo search result snippets."""
    all_candidates = []
    for result in results:
        snippet = (result.get("body") or "") + " " + (result.get("title") or "")
        url = result.get("href", "")
        tier = get_source_tier(url)
        for c in extract_candidates_from_text(snippet, company, designation):
            all_candidates.append({
                "name": c["name"],
                "source_url": url,
                "source_tier": tier,
                "context_score": c["context_score"],
                "is_former": c["is_former"],
                "snippet": c["window"],
            })
    return all_candidates


def extract_from_page(url: str, company: str, designation: str) -> list[dict]:
    """Scrape a specific page and extract name candidates (high-credibility sources only)."""
    text = fetch_page_text(url)
    if not text:
        return []
    tier = get_source_tier(url)
    return [
        {
            "name": c["name"],
            "source_url": url,
            "source_tier": tier,
            "context_score": c["context_score"],
            "is_former": c["is_former"],
            "snippet": c["window"],
        }
        for c in extract_candidates_from_text(text, company, designation)
    ]
