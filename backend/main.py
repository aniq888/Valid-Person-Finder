"""
main.py
FastAPI entry point for the Valid Person Finder tool.
"""

import logging
import os
import sys
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

# Local modules
from query_builder import build_queries, normalize_designation
from search import multi_query_search
from extractor import extract_from_snippets, extract_from_page, extract_from_wikipedia, get_source_tier
from scorer import score_candidates, parse_name

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Valid Person Finder",
    description="Find the person behind a company role using public sources.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ──────────────────────────── Request / Response models ──────────────────────


class SearchRequest(BaseModel):
    company: str
    designation: str
    use_crew: bool = False  # Toggle CrewAI bonus mode


class SearchResponse(BaseModel):
    first_name: Optional[str]
    last_name: Optional[str]
    full_name: Optional[str]
    current_title: str
    company: str
    source_url: Optional[str]
    confidence_score: float
    sources_checked: list[str]
    agent_mode: bool
    error: Optional[str]


# ──────────────────────────────── Core pipeline ──────────────────────────────


def run_standard_pipeline(company: str, designation: str) -> SearchResponse:
    """
    Standard (non-agentic) pipeline:
    1. Build query variations
    2. Search DuckDuckGo
    3. Extract names from snippets
    4. Optionally scrape top-tier pages
    5. Score candidates and return best
    """
    queries = build_queries(company, designation)
    logger.info(f"Queries: {queries}")

    results = multi_query_search(queries)
    logger.info(f"Total search results: {len(results)}")

    if not results:
        return SearchResponse(
            first_name=None,
            last_name=None,
            full_name=None,
            current_title=designation,
            company=company,
            source_url=None,
            confidence_score=0.0,
            sources_checked=[],
            agent_mode=False,
            error="No search results found. The company or designation may be too obscure.",
        )

    # Extract from snippets
    candidates = extract_from_snippets(results, company, designation)

    # Also scrape top-credibility pages (tier >= 3)
    high_tier_urls = [
        r["href"] for r in results
        if get_source_tier(r.get("href", "")) >= 3
    ][:3]  # limit to 3 pages to stay fast

    for url in high_tier_urls:
        page_candidates = extract_from_page(url, company, designation)
        candidates.extend(page_candidates)

    # Wikipedia oracle — try multiple name variants for best hit rate
    import re as _re
    _company_variants = [company]
    _stripped = _re.sub(r"\b(?:Inc\.?|Corp\.?|LLC|Ltd\.?|Limited|Motors|Group)\b", "", company, flags=_re.IGNORECASE).strip()
    if _stripped and _stripped != company:
        _company_variants.append(_stripped)
    # Also try without trailing punctuation
    _company_variants.append(company.rstrip(".,"))

    wiki_candidates = []
    for _variant in dict.fromkeys(_company_variants):  # unique, order-preserving
        wiki_candidates = extract_from_wikipedia(_variant, designation)
        if wiki_candidates:
            break
    candidates.extend(wiki_candidates)
    logger.info(f"Wikipedia oracle added {len(wiki_candidates)} candidates")

    logger.info(f"Total candidates: {len(candidates)}")

    best = score_candidates(candidates, company, designation)

    if not best:
        return SearchResponse(
            first_name=None,
            last_name=None,
            full_name=None,
            current_title=designation,
            company=company,
            source_url=None,
            confidence_score=0.0,
            sources_checked=[r.get("href", "") for r in results[:5]],
            agent_mode=False,
            error="Could not extract a person name from the search results.",
        )

    first, last = parse_name(best["name"])

    return SearchResponse(
        first_name=first,
        last_name=last,
        full_name=best["name"],
        current_title=designation,
        company=company,
        source_url=best["source_url"],
        confidence_score=best["confidence_score"],
        sources_checked=best["sources_checked"],
        agent_mode=False,
        error=None,
    )


def run_crew_pipeline(company: str, designation: str) -> SearchResponse:
    """
    CrewAI multi-agent pipeline: Researcher → Validator → Reporter.
    Requires OPENAI_API_KEY in environment.
    """
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        raise HTTPException(
            status_code=400,
            detail="OPENAI_API_KEY is required for CrewAI mode. Add it to your .env file.",
        )

    try:
        from crew import run_crew
        result = run_crew(company, designation)

        full_name = None
        fn = result.get("first_name") or ""
        ln = result.get("last_name") or ""
        if fn or ln:
            full_name = f"{fn} {ln}".strip()

        return SearchResponse(
            first_name=fn or None,
            last_name=ln or None,
            full_name=full_name,
            current_title=result.get("current_title", designation),
            company=company,
            source_url=result.get("source_url"),
            confidence_score=float(result.get("confidence_score", 0.0)),
            sources_checked=result.get("sources_checked", []),
            agent_mode=True,
            error=result.get("error"),
        )
    except Exception as e:
        logger.error(f"CrewAI pipeline error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ────────────────────────────────── Routes ───────────────────────────────────


@app.get("/health")
def health():
    return {"status": "ok", "service": "valid-person-finder"}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest):
    """
    Main endpoint: Find the person holding a designation at a company.
    """
    company = req.company.strip()
    designation = req.designation.strip()

    if not company or not designation:
        raise HTTPException(status_code=400, detail="company and designation are required.")

    if req.use_crew:
        return run_crew_pipeline(company, designation)
    else:
        return run_standard_pipeline(company, designation)


@app.get("/")
def root():
    return {
        "message": "Valid Person Finder API",
        "docs": "/docs",
        "search_endpoint": "POST /search",
    }
