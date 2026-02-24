"""
agents/reporter.py
CrewAI Reporter agent — formats the final structured JSON output.
"""

from crewai import Agent

reporter = Agent(
    role="Result Reporter",
    goal=(
        "Format the validated person information into a clean structured JSON output "
        "including first name, last name, current title, source URL, and a confidence score "
        "between 0.0 and 1.0. Handle cases where no person could be found gracefully."
    ),
    backstory=(
        "You are a precise data formatter. You take raw research results and package them "
        "into a consistent, machine-readable format. You assign confidence scores carefully: "
        "1.0 for confirmed from two high-authority sources, 0.7 for a single credible source, "
        "0.4 for uncertain or unverified results."
    ),
    tools=[],
    verbose=True,
    allow_delegation=False,
)
