
import json

from app.utils.json_helper import generate_valid_json


def match_researchers_to_profile(
    llm,
    profile,
    researchers,
    project_research_topics=None
):
    """
    Rank identified academic researchers against a candidate's CV.

    Researchers should contain information returned by the
    Author and University Identification Agent.
    """

    if not isinstance(profile, dict) or not profile:
        raise ValueError("A valid candidate profile is required.")

    if not researchers:
        return []

    project_research_topics = project_research_topics or []

    safe_researchers = []

    for index, researcher in enumerate(researchers, start=1):
        safe_researchers.append({
            "result_number": index,
            "author_name": researcher.get("author_name"),
            "paper_title": researcher.get("paper_title"),
            "current_university": researcher.get("current_university"),
            "department": researcher.get("department"),
            "country": researcher.get("country"),
            "academic_position": researcher.get(
                "academic_position", "Unknown"
            ),
            "official_email": researcher.get("official_email"),
            "faculty_profile_url": researcher.get(
                "faculty_profile_url"
            ),
            "research_interests": researcher.get(
                "research_interests", []
            ),
            "affiliation_verification": researcher.get(
                "affiliation_verification", "Not verified"
            ),
            "professor_status": researcher.get(
                "professor_status", "Not confirmed"
            ),
            "verification_notes": researcher.get(
                "verification_notes", ""
            ),
            "evidence": researcher.get("evidence", [])
        })

    prompt = f"""
You are an academic research matching and master's supervision
contact recommendation assistant.

Compare the candidate's CV, projects and research interests
with every supplied academic researcher.

Return ONLY valid JSON in this structure:

{{
    "ranked_researchers": [
        {{
            "result_number": 1,
            "research_match_score": 90,
            "research_alignment": "",
            "matching_research_areas": [],
            "relevant_candidate_projects": [],
            "relevant_candidate_skills": [],
            "potential_collaboration_ideas": [],
            "research_gaps": [],
            "academic_position_assessment": "",
            "university_verification_assessment": "",
            "contact_suitability": "Suitable for review",
            "recommendation": ""
        }}
    ]
}}

RULES:

1. Analyze every researcher.
2. Use result_number exactly as supplied.
3. Give a research match score between 0 and 100.
4. Base the score on research evidence, not university reputation.
5. Compare actual paper titles and research interests with
   the candidate's actual projects.
6. Never invent a publication, research area, skill or project.
7. Do not assume an author is a professor.
8. Do not assume a researcher is accepting master's students.
9. Do not treat an old paper affiliation as a verified current affiliation.
10. If current affiliation is not verified, explain that clearly.
11. A missing email does not mean the researcher is unsuitable.
12. Use "Suitable for review" when the research match is promising.
13. Use "Needs more verification" when important information is missing.
14. Use "Not suitable" when there is little relevant research alignment.
15. Suggest realistic research connections without claiming the
    candidate has already performed work they have not done.
16. Return valid JSON only. Do not include Markdown.

CANDIDATE PROFILE:
{json.dumps(profile, indent=2, ensure_ascii=False)}

CANDIDATE PROJECT RESEARCH TOPICS:
{json.dumps(project_research_topics, indent=2, ensure_ascii=False)}

ACADEMIC RESEARCHERS:
{json.dumps(safe_researchers, indent=2, ensure_ascii=False)}
"""

    analysis = generate_valid_json(llm, prompt)

    ranked = analysis.get("ranked_researchers", [])

    if not isinstance(ranked, list):
        raise ValueError("AI returned an invalid ranked_researchers list.")

    results = []
    used_numbers = set()

    for item in ranked:
        if not isinstance(item, dict):
            continue

        number = item.get("result_number")

        if not isinstance(number, int):
            continue

        if number < 1 or number > len(researchers):
            continue

        if number in used_numbers:
            continue

        used_numbers.add(number)

        original = researchers[number - 1].copy()

        score = item.get("research_match_score", 0)

        if not isinstance(score, (int, float)):
            score = 0

        item["research_match_score"] = max(
            0, min(100, score)
        )

        original["matching_analysis"] = item

        results.append(original)

    results.sort(
        key=lambda researcher: researcher[
            "matching_analysis"
        ]["research_match_score"],
        reverse=True
    )

    return results


# Keep compatibility with the previous professor matching function.
def match_professors(
    llm,
    profile,
    professors,
    research_interests=None
):
    return match_researchers_to_profile(
        llm=llm,
        profile=profile,
        researchers=professors,
        project_research_topics=research_interests or []
    )
