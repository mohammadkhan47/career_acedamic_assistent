
from app.utils.json_helper import generate_valid_json


def extract_cv_profile(llm, cv_text):

    if not cv_text or not cv_text.strip():
        raise ValueError("CV text is empty.")

    # Keep the CV input small to reduce token usage
    cv_text = cv_text[:5000]

    prompt = f"""
Extract the candidate's academic and professional information
from the CV below.

Return one valid JSON object with exactly these keys:

{{
  "personal_information": {{
    "name": "",
    "email": "",
    "location": ""
  }},
  "education": [],
  "skills": [],
  "projects": [],
  "work_experience": [],
  "publications": [],
  "research_interests": []
}}

Rules:
- Extract only information present in the CV.
- Do not invent missing information.
- Maximum 3 education entries.
- Maximum 10 skills.
- Maximum 5 projects.
- Maximum 3 work experience entries.
- Maximum 3 publications.
- Maximum 5 research interests.
- Keep descriptions short.
- Use empty strings or empty lists for missing information.
- Return JSON only.

CV:
{cv_text}
"""

    return generate_valid_json(
        llm,
        prompt,
        max_attempts=1
    )
