"""
crew.py
CrewAI multi-agent orchestration for the Valid Person Finder.
Researcher → Validator → Reporter pipeline.
"""

import json
import logging
import os
from crewai import Crew, Task

from agents.researcher import researcher
from agents.validator import validator
from agents.reporter import reporter

logger = logging.getLogger(__name__)


def run_crew(company: str, designation: str) -> dict:
    """
    Run the CrewAI pipeline for a given company + designation.
    Returns a parsed result dict on success, or an error dict.
    """
    research_task = Task(
        description=(
            f"Search for the person who holds the role of '{designation}' at '{company}'. "
            f"Try at least 3 different query variations such as:\n"
            f"  1. '{designation} of {company}'\n"
            f"  2. 'Who is the {designation} of {company}'\n"
            f"  3. '{company} {designation} LinkedIn'\n"
            f"Collect the top snippets that mention a person's full name in context of "
            f"the company and role. Return the top 3 candidate full names with the source URLs."
        ),
        agent=researcher,
        expected_output=(
            "A list of 1-3 candidate full names with their source URLs and the snippet "
            "context in which they appeared."
        ),
    )

    validation_task = Task(
        description=(
            f"Given the candidate names found for the role of '{designation}' at '{company}', "
            f"verify the most likely correct name by searching for a SECOND independent source "
            f"that confirms this person holds this role. "
            f"If the top candidate is confirmed, state it is verified. "
            f"If not, try to find the correct name from the second source."
        ),
        agent=validator,
        expected_output=(
            "The verified full name of the person, confirmation from a second source URL, "
            "and whether the finding is confirmed or uncertain."
        ),
    )

    reporting_task = Task(
        description=(
            f"Format the final result for company='{company}', designation='{designation}' "
            f"into a JSON object with exactly these fields:\n"
            f"  - first_name (string)\n"
            f"  - last_name (string)\n"
            f"  - current_title (string, the designation as found)\n"
            f"  - company (string)\n"
            f"  - source_url (string, the most credible source URL)\n"
            f"  - confidence_score (float 0.0-1.0)\n"
            f"  - sources_checked (list of URLs)\n"
            f"  - error (null or error message string)\n"
            f"Return ONLY the raw JSON object, no markdown, no explanation."
        ),
        agent=reporter,
        expected_output="A valid JSON object with the fields described.",
    )

    crew = Crew(
        agents=[researcher, validator, reporter],
        tasks=[research_task, validation_task, reporting_task],
        verbose=True,
    )

    try:
        result = crew.kickoff()
        raw = str(result).strip()
        # Try to parse as JSON
        # Sometimes the LLM wraps in markdown code fences
        if "```" in raw:
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        parsed = json.loads(raw)
        return parsed
    except json.JSONDecodeError as e:
        logger.warning(f"CrewAI output was not valid JSON: {e}")
        return {
            "first_name": None,
            "last_name": None,
            "current_title": designation,
            "company": company,
            "source_url": None,
            "confidence_score": 0.0,
            "sources_checked": [],
            "error": f"CrewAI output parse error: {e}",
        }
    except Exception as e:
        logger.error(f"CrewAI pipeline failed: {e}")
        return {
            "first_name": None,
            "last_name": None,
            "current_title": designation,
            "company": company,
            "source_url": None,
            "confidence_score": 0.0,
            "sources_checked": [],
            "error": str(e),
        }
