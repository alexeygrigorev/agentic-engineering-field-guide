"""Agentic Engineering Field Guide: what the shared Built In collector crawls and where it stores it."""
from pathlib import Path

from field_guide_core import GuideConfig

BUILTIN = "https://builtin.com/jobs?city={city}&state={state}&country={country}&allLocations=true"

CONFIG = GuideConfig.with_standard_layout(
    "Agentic Engineering",
    Path(__file__).resolve().parent,
    user_agent="AgenticEngineeringFieldGuide/1.0",
    cities={
        "london": {"name": "London, UK", "base_url": BUILTIN.format(city="London", state="England", country="GBR")},
        "berlin": {"name": "Berlin, Germany", "base_url": BUILTIN.format(city="Berlin", state="Berlin", country="DEU")},
        "newyork": {"name": "New York, USA", "base_url": BUILTIN.format(city="New+York", state="New+York", country="USA")},
    },
    roles=(
        "Software Engineer",
        "Software Developer",
        "Backend",
        "Frontend",
        "Full Stack",
        "Engineering Manager",
    ),
    commit_scope="London, Berlin, New York; all pages, deduped",
)
