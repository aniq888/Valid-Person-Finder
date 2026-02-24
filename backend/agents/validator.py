"""
agents/validator.py
CrewAI Validator agent — cross-validates the found name from a second source.
"""

from crewai import Agent
from langchain_community.tools import DuckDuckGoSearchRun

search_tool = DuckDuckGoSearchRun()

validator = Agent(
    role="Person Validator",
    goal=(
        "Given a candidate person name and company, verify this is correct by searching "
        "for at least one additional source that confirms this person holds the given role. "
        "If the name is wrong, flag it and provide the correct person if found."
    ),
    backstory=(
        "You are a fact-checker who never trusts a single source. You always cross-validate "
        "information from multiple independent sources before confirming it. You look for "
        "official company pages, Wikipedia, LinkedIn, Crunchbase, or reputable news outlets."
    ),
    tools=[search_tool],
    verbose=True,
    allow_delegation=False,
)
