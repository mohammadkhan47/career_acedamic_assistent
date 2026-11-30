
import os
import re
from urllib.parse import urlparse

from tavily import TavilyClient


# ==========================================================
# CONFIGURATION
# ==========================================================

EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE
)


# ==========================================================
# SAFE TEXT HELPERS
# ==========================================================

def safe_text(value, limit=None):
    """Convert possibly missing values into safe strings."""

    if value is None:
        return ""

    if isinstance(value, (list, dict)):
        value = str(value)

    result = str(value).strip()

    if limit:
        return result[:limit]

    return result


def get_page_text(item):
    """Safely combine Tavily search result fields."""

    if not isinstance(item, dict):
        return ""

    title = safe_text(item.get("title"))
    content = safe_text(item.get("content"))
    raw_content = safe_text(item.get("raw_content"))

    return "\n".join(
        value
        for value in [title, content, raw_content]
        if value
    )


# ==========================================================
# EMAIL EXTRACTION
# ==========================================================

def extract_emails(text):
    """Extract email addresses actually present in text."""

    if not text:
        return []

    return sorted({
        email.lower()
        for email in EMAIL_PATTERN.findall(text)
    })


# ==========================================================
# DOMAIN HELPERS
# ==========================================================

def get_domain(url):
    """Extract a normalized domain from a URL."""

    url = safe_text(url)

    if not url:
        return ""

    try:
        parsed = urlparse(url)

        domain = parsed.netloc.lower()

        if domain.startswith("www."):
            domain = domain[4:]

        return domain

    except Exception:
        return ""


def is_likely_university_domain(domain):
    """
    Basic institutional-domain screening.

    This is not proof of official ownership.
    """

    domain = safe_text(domain).lower()

    if not domain:
        return False

    indicators = (
        ".edu",
        ".ac.",
        ".edu.",
        ".university"
    )

    return any(
        indicator in domain
        for indicator in indicators
    )


def email_matches_domain(email, university_domain):
    """Check whether an email matches an institutional domain."""

    email = safe_text(email).lower()
    university_domain = safe_text(
        university_domain
    ).lower()

    if "@" not in email or not university_domain:
        return False

    email_domain = email.split("@")[-1]

    return (
        email_domain == university_domain
        or email_domain.endswith("." + university_domain)
    )


# ==========================================================
# PROFESSOR IDENTITY
# ==========================================================

def get_professor_name(professor):
    """Extract a professor name from a search result."""

    name = (
        professor.get("professor_name")
        or professor.get("name")
        or ""
    )

    name = safe_text(name)

    if name:
        return name

    title = safe_text(professor.get("title"))

    if title:
        return title.split("|")[0].strip()

    return ""


def identity_matches(name, text):
    """Check whether all meaningful name parts occur in page text."""

    name = safe_text(name)
    text = safe_text(text)

    if not name or not text:
        return False

    normalized_text = re.sub(
        r"[^a-z0-9 ]",
        " ",
        text.lower()
    )

    name_parts = [
        part.lower()
        for part in re.split(r"[\s,]+", name)
        if len(part) > 1
    ]

    if not name_parts:
        return False

    return all(
        re.search(
            r"\b" + re.escape(part) + r"\b",
            normalized_text
        )
        for part in name_parts
    )


# ==========================================================
# UNIVERSITY DOMAIN
# ==========================================================

def get_university_domain(professor):
    """
    Obtain the domain from an existing university URL.

    Never construct a domain from the university name.
    """

    urls = [
        professor.get("university_source_url"),
        professor.get("source_url")
    ]

    for url in urls:

        domain = get_domain(url)

        if is_likely_university_domain(domain):
            return domain

    return ""


# ==========================================================
# TAVILY SEARCH HELPER
# ==========================================================

def tavily_search(client, query, max_results=5):
    """Run a Tavily search with safe error handling."""

    try:

        response = client.search(
            query=query,
            search_depth="advanced",
            max_results=max_results,
            include_answer=False,
            include_raw_content="text"
        )

        if not isinstance(response, dict):
            return []

        results = response.get("results", [])

        if not isinstance(results, list):
            return []

        return results

    except Exception as error:

        print(
            f"Tavily search failed: {error}"
        )

        return []


# ==========================================================
# OFFICIAL PROFESSOR EMAIL SEARCH
# ==========================================================

def search_professor_official_page(
    client,
    professor_name,
    university,
    university_domain=""
):
    """
    Search for an official professor page and extract
    an email published on that page.

    Never guesses or constructs email addresses.
    """

    professor_name = safe_text(professor_name)
    university = safe_text(university)
    university_domain = safe_text(university_domain)

    if not professor_name:

        return {
            "email": "",
            "email_verification": "Professor name unavailable",
            "email_source_url": "",
            "email_evidence": "",
            "institutional_domain": university_domain
        }

    queries = []

    if university_domain:

        queries.append(
            f'"{professor_name}" "{university}" '
            f'email contact site:{university_domain}'
        )

        queries.append(
            f'"{professor_name}" faculty profile '
            f'site:{university_domain}'
        )

    else:

        queries.append(
            f'"{professor_name}" "{university}" '
            f'official faculty profile email'
        )

        queries.append(
            f'"{professor_name}" "{university}" '
            f'professor contact email university'
        )

    for query in queries:

        results = tavily_search(
            client,
            query,
            max_results=5
        )

        for item in results:

            if not isinstance(item, dict):
                continue

            url = safe_text(item.get("url"))

            if not url:
                continue

            domain = get_domain(url)

            # Require institutional domain.
            if university_domain:

                if not (
                    domain == university_domain
                    or domain.endswith(
                        "." + university_domain
                    )
                ):
                    continue

                expected_domain = university_domain

            else:

                if not is_likely_university_domain(domain):
                    continue

                expected_domain = domain

            page_text = get_page_text(item)

            # Require the professor's name on the page.
            if not identity_matches(
                professor_name,
                page_text
            ):
                continue

            emails = extract_emails(page_text)

            for email in emails:

                if email_matches_domain(
                    email,
                    expected_domain
                ):

                    return {
                        "email": email,
                        "email_verification": (
                            "Institutional-domain match; "
                            "professor name found on page"
                        ),
                        "email_source_url": url,
                        "email_evidence": page_text[:1500],
                        "institutional_domain": expected_domain
                    }

    return {
        "email": "",
        "email_verification": (
            "Not found on a matching institutional page"
        ),
        "email_source_url": "",
        "email_evidence": "",
        "institutional_domain": university_domain
    }


# ==========================================================
# PROFESSOR SEARCH FOR MULTIPLE UNIVERSITIES
# ==========================================================

def search_professors_for_universities(
    universities,
    research_interests=None,
    max_results_per_query=5
):
    """
    Discover professors at multiple universities and
    search for their published institutional email addresses.
    """

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError(
            "TAVILY_API_KEY is missing from .env"
        )

    if not universities:
        return []

    client = TavilyClient(api_key=api_key)

    researchers = []
    seen_urls = set()

    # ------------------------------------------------------
    # STEP 1: DISCOVER PROFESSORS
    # ------------------------------------------------------

    for university_data in universities:

        if not isinstance(university_data, dict):
            continue

        university_name = safe_text(
            university_data.get("university_name")
            or university_data.get("name")
        )

        country = safe_text(
            university_data.get("country")
        )

        if not university_name:
            continue

        topics = (
            research_interests
            or university_data.get("research_areas")
            or ["Computer Science", "Artificial Intelligence"]
        )

        if isinstance(topics, str):
            topics = [topics]

        topics = [
            safe_text(topic)
            for topic in topics
            if safe_text(topic)
        ][:3]

        if not topics:
            topics = [
                "Computer Science",
                "Artificial Intelligence"
            ]

        university_source_url = safe_text(
            university_data.get("source_url")
            or university_data.get("university_source_url")
        )

        university_domain = get_domain(
            university_source_url
        )

        if not is_likely_university_domain(
            university_domain
        ):
            university_domain = ""

        queries = []

        for topic in topics:

            queries.append(
                f"professors faculty researchers in "
                f"{topic} at {university_name} {country} "
                f"official university profile"
            )

        queries.append(
            f"official faculty professors Computer Science "
            f"Artificial Intelligence at {university_name} "
            f"{country}"
        )

        for query in queries:

            results = tavily_search(
                client,
                query,
                max_results=max_results_per_query
            )

            for item in results:

                if not isinstance(item, dict):
                    continue

                url = safe_text(item.get("url"))

                if not url or url in seen_urls:
                    continue

                seen_urls.add(url)

                title = safe_text(item.get("title"))
                content = safe_text(item.get("content"))

                researcher = {
                    "professor_name": (
                        title.split("|")[0].strip()
                        if title else ""
                    ),
                    "university": university_name,
                    "university_name": university_name,
                    "country": country,
                    "university_source_url": university_source_url,
                    "title": title,
                    "source_url": url,
                    "source_domain": get_domain(url),
                    "information": content[:1500],
                    "search_query": query,
                    "email": "",
                    "email_verification": "Not verified",
                    "email_source_url": "",
                    "email_evidence": "",
                    "institutional_domain": university_domain,
                    "professor_identity": "Not yet confirmed",
                    "supervision_status": "Not confirmed"
                }

                researchers.append(researcher)

    # ------------------------------------------------------
    # STEP 2: SEARCH FOR PROFESSOR EMAILS
    # ------------------------------------------------------

    print(
        f"\nFound {len(researchers)} professor search results."
    )

    print(
        "Searching for institutional email addresses...\n"
    )

    for researcher in researchers:

        name = get_professor_name(researcher)

        if not name:
            print(
                "Skipping a result because its professor "
                "name could not be identified."
            )
            continue

        university = safe_text(
            researcher.get("university")
        )

        university_domain = (
            researcher.get("institutional_domain")
            or get_university_domain(researcher)
        )

        print(
            f"Checking: {name} | {university}"
        )

        email_result = search_professor_official_page(
            client=client,
            professor_name=name,
            university=university,
            university_domain=university_domain
        )

        researcher.update(email_result)

        if researcher.get("email"):

            researcher["professor_identity"] = (
                "Name found on institutional page"
            )

            print(
                f"Email found: {researcher['email']}"
            )

        else:

            print(
                f"No verified email found for {name}"
            )

    print("\nProfessor search completed.")

    return researchers


# ==========================================================
# SINGLE UNIVERSITY SEARCH
# ==========================================================

def search_professors(
    university,
    research_area,
    max_results=10
):
    """
    Search professors at one university.

    Compatible with the existing main.py call:
        search_professors(
            university=researcher_university,
            research_area=research_area,
            max_results=3
        )
    """

    if isinstance(university, str):

        university_data = {
            "university_name": safe_text(university),
            "country": "",
            "research_areas": [
                safe_text(research_area)
            ]
        }

    elif isinstance(university, dict):

        university_data = university

    else:

        raise ValueError(
            "University must be a name or dictionary."
        )

    research_area = safe_text(research_area)

    results = search_professors_for_universities(
        universities=[university_data],
        research_interests=(
            [research_area]
            if research_area else None
        ),
        max_results_per_query=max_results
    )

    return results
