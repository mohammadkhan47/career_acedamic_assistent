
import os
from tavily import TavilyClient


def discover_universities(
    llm,
    profile,
    country,
    max_universities=8
):
    """
    Discover Master's universities and programs in the
    selected country using CV research interests.
    """

    if not country or not country.strip():
        raise ValueError("Please select a country.")

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("TAVILY_API_KEY is missing from .env")

    client = TavilyClient(api_key=api_key)

    research_interests = profile.get("research_interests", [])
    skills = profile.get("skills", [])
    projects = profile.get("projects", [])

    topics = research_interests[:3]

    if not topics:
        topics = ["Computer Science", "Artificial Intelligence"]

    queries = []

    for topic in topics:
        queries.append(
            f"Official universities in {country} offering "
            f"Master's programs related to {topic} for "
            f"international students"
        )

    queries.append(
        f"Official university Master's programs in "
        f"Computer Science Artificial Intelligence and "
        f"Software Engineering in {country}"
    )

    universities = []
    seen_urls = set()

    for query in queries:
        try:
            response = client.search(
                query=query,
                search_depth="advanced",
                max_results=5,
                include_answer=False
            )

            for item in response.get("results", []):
                url = item.get("url", "").strip()

                if not url or url in seen_urls:
                    continue

                seen_urls.add(url)

                universities.append({
                    "university_name": item.get("title", ""),
                    "country": country,
                    "research_areas": topics,
                    "matching_projects": projects[:3],
                    "relevance_reason": (
                        "Potential match based on the candidate's "
                        "research interests. Verify the actual "
                        "Master's program on the official website."
                    ),
                    "source_url": url,
                    "source_title": item.get("title", ""),
                    "source_information": item.get(
                        "content", ""
                    )[:1000],
                    "verification_status": "Needs verification"
                })

                if len(universities) >= max_universities:
                    return universities

        except Exception as error:
            print(f"University discovery error: {error}")

    return universities
