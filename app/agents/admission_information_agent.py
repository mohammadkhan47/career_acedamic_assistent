
import os
from tavily import TavilyClient


def search_admission_information(
    country,
    university,
    program="Master's in Computer Science",
    max_results=5
):
    """
    Retrieve Master's admission information from official
    university sources.
    """

    if not country or not university:
        raise ValueError("Country and university are required.")

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("TAVILY_API_KEY is missing from .env")

    client = TavilyClient(api_key=api_key)

    queries = [
        f"{university} {country} official {program} admission requirements international students",
        f"{university} {country} official Master's tuition fees application deadlines",
        f"{university} {country} official international student scholarships funding Master's",
        f"{university} {country} official international student visa financial requirements"
    ]

    results = []
    seen_urls = set()

    for query in queries:
        try:
            response = client.search(
                query=query,
                search_depth="advanced",
                max_results=max_results,
                include_answer=False
            )

            for item in response.get("results", []):
                url = item.get("url", "").strip()

                if not url or url in seen_urls:
                    continue

                seen_urls.add(url)

                results.append({
                    "country": country,
                    "university": university,
                    "program": program,
                    "title": item.get("title", ""),
                    "source_url": url,
                    "information": item.get("content", "")[:1500],
                    "search_query": query,
                    "verification_status": "Needs verification"
                })

        except Exception as error:
            print(f"Admission search error: {error}")

    return results
