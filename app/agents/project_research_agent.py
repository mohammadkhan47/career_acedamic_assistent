
import json

from app.utils.json_helper import generate_valid_json


def extract_project_research_topics(llm, profile):
    """
    Convert CV projects into research-paper search topics.

    Uses only information available in the candidate's CV profile.
    """

    projects = profile.get("projects", [])

    if not projects:
        return {
            "research_topics": [],
            "message": "No projects were found in the CV profile."
        }

    prompt = f"""
You are an academic research discovery assistant.

Analyze the candidate's projects and convert them into
research topics that can be used to search academic papers.

Return ONLY valid JSON in this structure:

{{
    "research_topics": [
        {{
            "project_name": "",
            "project_summary": "",
            "core_research_area": "",
            "related_research_areas": [],
            "research_keywords": [],
            "technical_methods": [],
            "technologies": [],
            "paper_search_queries": [],
            "academic_relevance": ""
        }}
    ]
}}

RULES:

- Analyze every project provided.
- Keep each project separate.
- Extract only technologies and methods supported by the profile.
- Distinguish implemented features from planned or proposed features.
- Convert project features into academic research topics.
- Generate specific queries suitable for academic paper searches.
- Do not invent publications or claim that the candidate published a paper.
- Do not invent research methods that are not supported by the project.
- Make keywords useful for finding relevant research papers.
- Return valid JSON only.
- Do not include Markdown.

CANDIDATE PROJECTS:
{json.dumps(projects, indent=2, ensure_ascii=False)}

CANDIDATE SKILLS:
{json.dumps(profile.get("skills", []), indent=2, ensure_ascii=False)}

CANDIDATE RESEARCH INTERESTS:
{json.dumps(profile.get("research_interests", []), indent=2, ensure_ascii=False)}
"""

    result = generate_valid_json(llm, prompt)

    topics = result.get("research_topics", [])

    if not isinstance(topics, list):
        raise ValueError("AI returned an invalid research_topics list.")

    return {
        "research_topics": topics,
        "message": f"Extracted research topics from {len(topics)} projects."
    }
