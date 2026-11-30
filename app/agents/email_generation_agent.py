
def safe_text(value, limit=400):
    """Convert profile information into short text."""

    if value is None:
        return ""

    if isinstance(value, str):
        return value[:limit]

    if isinstance(value, list):
        return ", ".join(
            str(item)[:100]
            for item in value[:6]
        )[:limit]

    if isinstance(value, dict):
        return str(value)[:limit]

    return str(value)[:limit]


def get_personal_information(profile):
    """Support nested and top-level CV profile structures."""

    return (
        profile.get("personal_information")
        or profile.get("personal_info")
        or profile
    )


def get_response_text(response):
    """Extract plain text from the LLM response."""

    content = getattr(response, "content", "")

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = []

        for item in content:
            if isinstance(item, dict):
                if item.get("text"):
                    parts.append(str(item["text"]))
            elif isinstance(item, str):
                parts.append(item)

        return "\n".join(parts).strip()

    return ""


def generate_professor_email(llm, profile, professor):
    """
    Generate a professor outreach email without JSON parsing.

    Returns:
        recipient
        subject
        email_body
        personalization_reason

    This function does not send emails.
    """

    if llm is None:
        raise ValueError("LLM instance is missing.")

    if not isinstance(profile, dict):
        raise ValueError("CV profile must be a dictionary.")

    if not isinstance(professor, dict):
        raise ValueError("Professor information must be a dictionary.")

    personal = get_personal_information(profile)

    # Candidate information
    candidate_name = safe_text(
        personal.get("name") or "Student", 100
    )

    candidate_email = safe_text(
        personal.get("email"), 150
    )

    education = safe_text(
        profile.get("education"), 350
    )

    skills = safe_text(
        profile.get("skills"), 300
    )

    projects = safe_text(
        profile.get("projects"), 350
    )

    experience = safe_text(
        profile.get("work_experience"), 250
    )

    research_interests = safe_text(
        profile.get("research_interests"), 250
    )

    # Professor information
    professor_name = safe_text(
        professor.get("professor_name")
        or professor.get("name")
        or "", 120
    )

    university = safe_text(
        professor.get("university")
        or professor.get("university_name")
        or "the university", 150
    )

    research_information = safe_text(
        professor.get("matching_analysis")
        or professor.get("research_alignment")
        or professor.get("information")
        or professor.get("description")
        or "", 500
    )

    # Use only an email already supplied by the professor record.
    recipient = safe_text(
        professor.get("email")
        or professor.get("recipient")
        or "", 150
    )

    display_name = professor_name or "Professor"

    subject = (
        "Inquiry About Master's Research Opportunities"
    )

    # Short prompt: request plain text, NOT JSON.
    prompt = f"""
Write a professional academic email.

STUDENT:
Name: {candidate_name}
Education: {education}
Skills: {skills}
Projects: {projects}
Experience: {experience}
Research interests: {research_interests}

PROFESSOR:
Name: {display_name}
University: {university}
Research information: {research_information}

INSTRUCTIONS:
- Address the professor respectfully.
- Introduce the student briefly.
- Mention relevant education, skills, or projects.
- Explain the research connection using only the information supplied.
- Ask about Master's research opportunities and possible supervision.
- Do not claim the professor is accepting students.
- Do not invent achievements or research publications.
- Keep the email between 120 and 170 words.
- Include a greeting and a professional closing.
- Do not include a subject line.
- Return ONLY the email body as plain text.
- Do not return JSON or Markdown code fences.

Write the email now.
"""

    print("Generating professor email...")

    response = llm.invoke(prompt)

    email_body = get_response_text(response)

    print("Email response length:", len(email_body))

    if not email_body:
        metadata = getattr(
            response,
            "response_metadata",
            {}
        )

        raise ValueError(
            "The AI returned an empty email. "
            f"Response metadata: {metadata}"
        )

    # Remove accidental Markdown code fences.
    email_body = (
        email_body
        .replace("```text", "")
        .replace("```", "")
        .strip()
    )

    # Construct the result in Python instead of asking
    # the AI to generate JSON.
    email_data = {
        "recipient": recipient,
        "subject": subject,
        "email_body": email_body,
        "personalization_reason": (
            "The email was tailored using the candidate's "
            "education, skills, projects and the supplied "
            "professor research information."
        )
    }

    return email_data
