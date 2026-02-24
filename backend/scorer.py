"""
scorer.py
Computes a confidence score for candidate name based on:
- Number of distinct sources
- Source credibility tier
- Context relevance score (proximity to company + designation)
- Whether name is marked as "former" (deprioritized)
"""

import re
import math
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def normalize_name(name: str) -> str:
    """Normalize a name: lowercase, strip extra spaces."""
    return re.sub(r"\s+", " ", name.strip().lower())


def score_candidates(
    candidates: list[dict],
    company: str,
    designation: str,
) -> Optional[dict]:
    """
    Aggregate candidate votes and compute a composite confidence score.
    Returns the best candidate dict, or None.
    """
    if not candidates:
        return None

    # Group by normalized name
    name_map: dict[str, list[dict]] = {}
    for c in candidates:
        key = normalize_name(c["name"])
        if key not in name_map:
            name_map[key] = []
        name_map[key].append(c)

    best = None
    best_score = -1.0

    for norm_name, group in name_map.items():
        distinct_urls = {c["source_url"] for c in group}
        source_count = len(distinct_urls)
        max_tier = max(c["source_tier"] for c in group)

        # Average context score (0–5)
        avg_context = sum(c.get("context_score", 0) for c in group) / len(group)
        max_context = max(c.get("context_score", 0) for c in group)

        # Former penalty: if the majority of occurrences are "former", demote heavily
        former_count = sum(1 for c in group if c.get("is_former"))
        former_ratio = former_count / len(group)
        former_penalty = former_ratio * 0.5

        # Score components:
        # 1. Source tier: max credibility of any source mentioning this name (0–0.35)
        tier_score = (max_tier / 5.0) * 0.35

        # 2. Source count: log-scaled, more sources = more confidence (0–0.25)
        count_score = (min(math.log1p(source_count), math.log1p(8)) / math.log1p(8)) * 0.25

        # 3. Context score: how often name appears adjacent to company+role (0–0.40)
        context_score = (min(max_context, 5) / 5.0) * 0.40

        # Apply former penalty
        raw_score = tier_score + count_score + context_score - former_penalty
        score = round(max(0.0, raw_score), 3)

        logger.debug(
            f"  {norm_name}: tier={tier_score:.2f} count={count_score:.2f} "
            f"ctx={context_score:.2f} former_pen={former_penalty:.2f} → {score:.3f}"
        )

        if score > best_score:
            best_score = score
            # Pick the highest-tier, highest-context source for this name
            best_candidate = max(group, key=lambda c: (c["source_tier"], c.get("context_score", 0)))
            best = {
                "name": best_candidate["name"],
                "source_url": best_candidate["source_url"],
                "confidence_score": score,
                "sources_checked": sorted(distinct_urls),
                "snippet": best_candidate.get("snippet", ""),
                "source_count": source_count,
                "is_former": former_ratio > 0.5,
            }

    return best


def parse_name(full_name: str) -> tuple[str, str]:
    """Split full name into first and last name."""
    parts = full_name.strip().split()
    if len(parts) == 0:
        return ("", "")
    if len(parts) == 1:
        return (parts[0], "")
    return (" ".join(parts[:-1]), parts[-1])
