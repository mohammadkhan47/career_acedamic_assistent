
import os
from urllib.parse import urlparse

from tavily import TavilyClient
from app.utils.json_helper import generate_valid_json


# ==================================================
# PREPARE CANDIDATE PROFILE
# ==================================================

def prepare_candidate_profile(profile):

    personal = (
        profile.get("personal_information")
        or profile.get("personal_info")
        or profile
    )

    return {
        "name": personal.get("name", "Not provided"),
        "education": profile.get("education", [])[:2],
        "skills": profile.get("skills", [])[:7],
        "projects": profile.get("projects", [])[:3],
        "work_experience": profile.get("work_experience", [])[:2],
        "research_interests": profile.get("research_interests", [])[:3]
    }


# ==================================================
# DEFAULT SCHOLARSHIP RESULT
# ==================================================

def default_scholarship(source):

    return {
        "name": source.get("title", "Scholarship details unavailable"),
        "provider": "Not stated in source",
        "funding_category": "Not stated in source",
        "tuition_coverage": "Not stated in source",
        "monthly_stipend": "Not stated in source",
        "accommodation": "Not stated in source",
        "travel_benefits": "Not stated in source",
        "eligible_nationalities": "Not stated in source",
        "pakistani_applicant_eligibility": "Unclear",
        "academic_requirements": "Not stated in source",
        "minimum_cgpa": "Not stated in source",
        "application_deadline": "Not stated in source",
        "required_documents": [],
        "application_process": "Check the original source.",
        "cv_match": {
            "eligibility_status": "Cannot determine",
            "matching_qualifications": [],
            "missing_requirements": [],
            "match_assessment": (
                "Insufficient verified information to determine eligibility."
            )
        },
        "evidence_summary": source.get("information", ""),
        "source_url": source.get("source_url", ""),
        "verification_status": "Needs manual verification"
    }


# ==================================================
# ANALYZE ONE SCHOLARSHIP SOURCE
# ==================================================

def analyze_one_scholarship(llm, profile, source):

    candidate = prepare_candidate_profile(profile)

    # Keep source text short to reduce token usage.
    source_information = source.get("information", "")[:550]

    prompt = f"""
You are an academic scholarship research assistant.

Analyze ONLY the supplied source and compare it with the candidate.

CANDIDATE:
{candidate}

SOURCE:
Title: {source.get("title", "")}
URL: {source.get("source_url", "")}
Information: {source_information}

Return ONLY one valid JSON object with this exact structure:

{{
    "name": "",
    "provider": "",
    "funding_category": "",
    "tuition_coverage": "",
    "monthly_stipend": "",
    "accommodation": "",
    "travel_benefits": "",
    "eligible_nationalities": "",
    "pakistani_applicant_eligibility": "",
    "academic_requirements": "",
    "minimum_cgpa": "",
    "application_deadline": "",
    "required_documents": [],
    "application_process": "",
    "eligibility_status": "",
    "matching_qualifications": [],
    "missing_requirements": [],
    "match_assessment": "",
    "evidence_summary": ""
}}

RULES:

1. Use only information supported by the source.
2. Do not invent amounts, deadlines, requirements or benefits.
3. For missing information, write "Not stated in source".
4. Pakistani eligibility must be:
   "Explicitly eligible", "Not eligible", "Not mentioned", or "Unclear".
5. Never assume Pakistan is eligible just because international students are mentioned.
6. Funding category must be:
   "Fully funded", "Partially funded", "Tuition waiver",
   "Other", or "Not stated in source".
7. Do not assume a CGPA if it is missing from the CV.
8. Eligibility status must be:
   "Potentially eligible", "Likely not eligible", or "Cannot determine".
9. Do not claim guaranteed admission or scholarship eligibility.
10. Keep every answer short.
11. Return a JSON object, not a JSON array.
12. No Markdown and no explanations outside JSON.
"""

    result = generate_valid_json(
        llm,
        prompt,
        max_attempts=1
    )

    if not isinstance(result, dict):
        raise ValueError("AI returned an unexpected scholarship format.")

    return result


# ==================================================
# MAIN SCHOLARSHIP SEARCH AGENT
# ==================================================

def search_scholarships(
    llm,
    country,
    profile,
    max_results=8
):

    if not country or not country.strip():
        raise ValueError("Please select a country.")

    if not isinstance(profile, dict) or not profile:
        raise ValueError("A valid CV profile is required.")

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("TAVILY_API_KEY is missing from .env")

    if llm is None:
        raise ValueError("An LLM instance is required.")

    client = TavilyClient(api_key=api_key)

    candidate = prepare_candidate_profile(profile)

    interests = candidate.get("research_interests", [])

    queries = [
        (
            f"Official government scholarships for international "
            f"Master's students in {country}"
        ),
        (
            f"Official fully funded university Master's scholarships "
            f"for international students in {country}"
        ),
        (
            f"Official partial scholarships and tuition waivers "
            f"for international Master's students in {country}"
        ),
        (
            f"Official scholarships in {country} for Pakistani "
            f"Master's applicants"
        )
    ]

    if interests:

        topics = ", ".join(str(item) for item in interests[:3])

        queries.append(
            f"Official Master's scholarships in {country} "
            f"for international students in {topics}"
        )

    # ----------------------------------------------
    # SEARCH WITH TAVILY
    # ----------------------------------------------

    sources = []
    seen_urls = set()

    for query in queries:

        try:

            response = client.search(
                query=query,
                search_depth="basic",
                max_results=4,
                include_answer=False
            )

            for item in response.get("results", []):

                url = (item.get("url") or "").strip()

                if not url or url in seen_urls:
                    continue

                seen_urls.add(url)

                sources.append({
                    "title": item.get("title", ""),
                    "source_url": url,
                    "source_domain": urlparse(url).netloc,
                    "information": (
                        item.get("content", "")[:550]
                    ),
                    "search_query": query
                })

                if len(sources) >= max_results:
                    break

        except Exception as error:

            print(f"Scholarship search error: {error}")

        if len(sources) >= max_results:
            break

    if not sources:
        return []

    # ----------------------------------------------
    # ANALYZE EACH SOURCE INDIVIDUALLY
    # ----------------------------------------------

    final_results = []

    for index, source in enumerate(sources):

        print(
            f"Analyzing scholarship source "
            f"{index + 1}/{len(sources)}..."
        )

        final_item = default_scholarship(source)

        try:

            scholarship = analyze_one_scholarship(
                llm=llm,
                profile=profile,
                source=source
            )

            # Extract scholarship details.
            fields = [
                "name",
                "provider",
                "funding_category",
                "tuition_coverage",
                "monthly_stipend",
                "accommodation",
                "travel_benefits",
                "eligible_nationalities",
                "pakistani_applicant_eligibility",
                "academic_requirements",
                "minimum_cgpa",
                "application_deadline",
                "application_process",
                "evidence_summary"
            ]

            for field in fields:

                value = scholarship.get(field)

                if value:
                    final_item[field] = value

            # Required documents.
            documents = scholarship.get("required_documents", [])

            if isinstance(documents, list):
                final_item["required_documents"] = documents

            # CV matching.
            allowed_statuses = [
                "Potentially eligible",
                "Likely not eligible",
                "Cannot determine"
            ]

            status = scholarship.get("eligibility_status")

            if status not in allowed_statuses:
                status = "Cannot determine"

            matching_qualifications = scholarship.get(
                "matching_qualifications", []
            )

            missing_requirements = scholarship.get(
                "missing_requirements", []
            )

            final_item["cv_match"] = {
                "eligibility_status": status,
                "matching_qualifications": (
                    matching_qualifications
                    if isinstance(matching_qualifications, list)
                    else []
                ),
                "missing_requirements": (
                    missing_requirements
                    if isinstance(missing_requirements, list)
                    else []
                ),
                "match_assessment": scholarship.get(
                    "match_assessment",
                    "Review the original scholarship requirements."
                )
            }

            final_item["verification_status"] = (
                "AI extracted from search results. "
                "Verify details on the official scholarship website."
            )

        except Exception as error:

            print(
                f"Scholarship source {index + 1} analysis failed: {error}"
            )

            final_item["verification_status"] = (
                "AI extraction failed. "
                "Original source retained for manual review."
            )

        # Always preserve the original source.
        final_item["source_url"] = source["source_url"]

        final_results.append(final_item)

    return final_results
