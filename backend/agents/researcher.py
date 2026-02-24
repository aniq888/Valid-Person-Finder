"""
agents/researcher.py
CrewAI Researcher agent — performs searches and gathers raw data.
"""

from crewai import Agent
from langchain_community.tools import DuckDuckGoSearchRun

search_tool = DuckDuckGoSearchRun()

researcher = Agent(
    role="Person Researcher",
    goal=(
        "Find the full name of the person holding a specific designation at a company "
        "using public search engines. Search for multiple query variations and collect "
        "the most relevant snippets mentioning the person's name."
    ),
    backstory=(
        "You are an expert at finding contact information and leadership details. "
        "You use search engines creatively, varying your queries to maximize coverage. "
        "You never give up on the first query if results are weak — you try alternatives."
    ),
    tools=[search_tool],
    verbose=True,
    allow_delegation=False,
)
