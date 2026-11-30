
import os
import json
from tavily import TavilyClient

from app.utils.json_helper import generate_valid_json


def search_author_information(author_name, paper_title, university_hint=None):
    """Search for an author's current academic information."""

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError(
            "TAVILY_API_KEY is missing. Check your .env file."
        )

    client = TavilyClient(api_key=api_key)

    query = f"""
    Find the current academic profile of researcher {author_name}.

    Research paper: {paper_title}
    Previous paper affiliation: {university_hint or "Unknown"}

    Find:
    - Current university or research institution
    - Official university faculty profile
    - Current academic position
    - Research interests
    - Official university email address
    - Research laboratory or department

    Prioritize official university websites.
    Do not assume the old paper affiliation is current.
    """

    response = client.search(
        query=query,
        search_depth="advanced",
        max_results=8,
        include_answer=False
    )

    return [
        {
            "title": result.get("title", ""),
            "url": result.get("url", ""),
            "information": result.get("content", "")[:2500]
        }
        for result in response.get("results", [])
    ]


def identify_author_university(
    llm,
    author_name,
    paper_title,
    search_results,
    university_hint=None
):
    """Use AI to analyze evidence about an author's current affiliation."""

    if not search_results:
        return {
            "author_name": author_name,
            "paper_title": paper_title,
            "current_university": None,
            "academic_position": "Unknown",
            "official_email": None,
            "faculty_profile_url": None,
            "research_interests": [],
            "affiliation_verification": "Not verified",
            "professor_status": "Not confirmed",
            "evidence": []
        }

    prompt = f"""
You are an academic researcher verification assistant.

Identify the current academic affiliation of this paper author.

Return ONLY valid JSON:

{{
    "author_name": "",
    "paper_title": "",
    "current_university": null,
    "department": null,
    "country": null,
    "academic_position": "Unknown",
    "official_email": null,
    "faculty_profile_url": null,
    "research_interests": [],
    "affiliation_verification": "Not verified",
    "professor_status": "Not confirmed",
    "evidence": [],
    "verification_notes": ""
}}

Rules:

- Use only the supplied search evidence.
- Do not confuse paper authors with professors.
- Do not assume an author is currently employed by the
  university listed on an old publication.
- Prefer current official university faculty profiles.
- Extract an email only if explicitly shown in the evidence.
- Mark affiliation as Verified only if evidence from an
  official university source supports the current affiliation.
- Professor status must be Confirmed only if an official
  source establishes an academic position such as Professor,
  Associate Professor or Assistant Professor.
- If evidence is insufficient, use Unknown or Not verified.
- Do not invent information.
- Include source URLs in the evidence list.
- Return valid JSON only.

AUTHOR:
{author_name}

PAPER:
{paper_title}

PREVIOUS PAPER AFFILIATION:
{university_hint or "Unknown"}

SEARCH EVIDENCE:
{json.dumps(search_results, indent=2, ensure_ascii=False)}
"""

    result = generate_valid_json(llm, prompt)

    result["author_name"] = author_name
    result["paper_title"] = paper_title

    return result


def identify_authors_and_universities(
    llm,
    papers,
    max_authors_per_paper=5
):
    """
    Identify authors and current universities from supplied papers.

    Papers must contain:
        title
        authors
        publication_year (optional)
    """

    if not papers:
        return []

    results = []
    processed_authors = set()

    for paper in papers:

        paper_title = paper.get("title", "")

        if not paper_title:
            continue

        authors = paper.get("authors", [])

        for author in authors[:max_authors_per_paper]:

            if isinstance(author, dict):
                author_name = author.get("author_name", "")
                affiliations = author.get(
                    "affiliations_listed_on_paper", []
                )
            else:
                author_name = str(author)
                affiliations = []

            author_name = author_name.strip()

            if not author_name:
                continue

            author_key = author_name.lower()

            if author_key in processed_authors:
                continue

            processed_authors.add(author_key)

            university_hint = None

            if affiliations:
                first_affiliation = affiliations[0]
                if isinstance(first_affiliation, dict):
                    university_hint = first_affiliation.get("name")

            print(f"Verifying author: {author_name}")

            try:
                search_results = search_author_information(
                    author_name=author_name,
                    paper_title=paper_title,
                    university_hint=university_hint
                )

                author_result = identify_author_university(
                    llm=llm,
                    author_name=author_name,
                    paper_title=paper_title,
                    search_results=search_results,
                    university_hint=university_hint
                )

                results.append(author_result)

            except Exception as error:
                print(
                    f"Could not verify {author_name}: {error}"
                )

                results.append({
                    "author_name": author_name,
                    "paper_title": paper_title,
                    "current_university": None,
                    "academic_position": "Unknown",
                    "official_email": None,
                    "faculty_profile_url": None,
                    "research_interests": [],
                    "affiliation_verification": "Not verified",
                    "professor_status": "Not confirmed",
                    "evidence": [],
                    "verification_notes": str(error)
                })

    return results
