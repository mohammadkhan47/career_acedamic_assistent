
import os
import re
import base64
from pathlib import Path
from email.mime.text import MIMEText

import streamlit as st
from dotenv import load_dotenv
from pypdf import PdfReader

from langchain_groq import ChatGroq

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Existing workflow and agents
from app.graph.cv_workflow import create_cv_workflow

from app.agents.scholarship_search_agent import search_scholarships
from app.agents.university_discovery_agent import discover_universities
from app.agents.admission_information_agent import (
    search_admission_information
)

from app.agents.professor_search_agent import search_professors
from app.agents.professor_matching_agent import match_professors
from app.agents.email_generation_agent import generate_professor_email


# ==========================================================
# CONFIGURATION
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")
for key in ["GROQ_API_KEY", "TAVILY_API_KEY"]:
    if key not in os.environ and key in st.secrets:
        os.environ[key] = str(st.secrets[key])

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose"
]

COUNTRIES = [
    "China",
    "Germany",
    "Japan",
    "South Korea",
    "United Kingdom",
    "United States",
    "Australia",
    "Canada",
    "Italy",
    "France",
    "Malaysia",
    "Turkey",
    "Netherlands",
    "Sweden",
    "Finland",
    "Switzerland",
    "Norway",
    "Denmark",
    "Ireland",
    "New Zealand",
    "Austria",
    "Belgium",
    "Spain",
    "Portugal",
    "Poland",
    "Czech Republic",
    "Hungary",
    "Singapore",
    "Saudi Arabia",
    "United Arab Emirates"
]

st.set_page_config(
    page_title="AI Academic & Scholarship Assistant",
    page_icon="🎓",
    layout="wide"
)


# ==========================================================
# GROQ MODEL
# ==========================================================


# GROQ MODEL
# ==========================================================

@st.cache_resource
def get_llm():

    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing from .env")

    return ChatGroq(
        model="openai/gpt-oss-20b",
        api_key=api_key,
        temperature=0,
        max_tokens=4000,
        max_retries=1,
        reasoning_effort="low",
        reasoning_format="hidden"
    )



# ==========================================================
# PDF EXTRACTION
# ==========================================================

def extract_pdf_text(uploaded_file):

    reader = PdfReader(uploaded_file)

    pages = []

    for page in reader.pages:

        page_text = page.extract_text() or ""

        if page_text.strip():
            pages.append(page_text)

    return "\n".join(pages).strip()


# ==========================================================
# GMAIL AUTHENTICATION
# ==========================================================

def get_gmail_service():

    credentials_path = BASE_DIR / "credentials.json"
    token_path = BASE_DIR / "token.json"

    if not credentials_path.exists():
        raise FileNotFoundError(
            "credentials.json is missing from the project root."
        )

    creds = None

    if token_path.exists():

        creds = Credentials.from_authorized_user_file(
            str(token_path),
            GMAIL_SCOPES
        )

    if creds and creds.expired and creds.refresh_token:

        creds.refresh(Request())

    if not creds or not creds.valid:

        flow = InstalledAppFlow.from_client_secrets_file(
            str(credentials_path),
            GMAIL_SCOPES
        )

        creds = flow.run_local_server(port=0)

    with open(token_path, "w", encoding="utf-8") as file:
        file.write(creds.to_json())

    return build(
        "gmail",
        "v1",
        credentials=creds
    )


# ==========================================================
# CREATE GMAIL DRAFT
# ==========================================================

def create_gmail_draft(service, recipient, subject, body):

    message = MIMEText(
        body,
        "plain",
        "utf-8"
    )

    message["to"] = recipient
    message["subject"] = subject

    encoded_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode()

    draft = {
        "message": {
            "raw": encoded_message
        }
    }

    return service.users().drafts().create(
        userId="me",
        body=draft
    ).execute()


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def get_analysis(professor):

    if not isinstance(professor, dict):
        return {}

    analysis = professor.get("matching_analysis") or {}

    return analysis if isinstance(analysis, dict) else {}


def get_professor_name(professor):

    analysis = get_analysis(professor)

    return str(
        professor.get("professor_name")
        or analysis.get("professor_name")
        or professor.get("name")
        or professor.get("author_name")
        or professor.get("title")
        or "Researcher"
    ).strip()


def get_professor_email(professor):

    analysis = get_analysis(professor)

    email = (
        professor.get("email")
        or professor.get("official_email")
        or professor.get("recipient")
        or analysis.get("official_email")
        or ""
    )

    return str(email).strip()


def get_professor_university(professor):

    analysis = get_analysis(professor)

    return str(
        professor.get("university")
        or professor.get("university_name")
        or professor.get("current_university")
        or analysis.get("university")
        or "University not confirmed"
    ).strip()


def is_valid_email(email):

    if not isinstance(email, str):
        return False

    pattern = (
        r"^[A-Za-z0-9._%+-]+@"
        r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
    )

    return bool(
        re.fullmatch(pattern, email.strip())
    )


def normalize_professor_results(result):

    if isinstance(result, list):
        return result

    if isinstance(result, dict):

        professors = result.get("professors", [])

        if isinstance(professors, list):
            return professors

    return []


def display_search_results(results, title_key="title"):

    if not results:
        st.info("No results found.")
        return

    for index, item in enumerate(results, start=1):

        title = (
            item.get(title_key)
            or item.get("university_name")
            or "Search result"
        )

        with st.expander(f"{index}. {title}"):

            information = (
                item.get("information")
                or item.get("source_information")
                or ""
            )

            if information:
                st.write(information)

            url = item.get("source_url") or ""

            if url:
                st.markdown(
                    f"[Open source website]({url})"
                )

            st.caption(
                item.get(
                    "verification_status",
                    "Needs verification"
                )
            )



# ==========================================================
# SESSION STATE
# ==========================================================

defaults = {
    "cv_profile": None,
    "cv_filename": None,

    "selected_country": "",

    "scholarships": [],
    "universities": [],
    "admission_information": [],

    "professors": [],

    "academic_ready": False,
    "professor_search_ready": False
}

for key, value in defaults.items():

    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================================
# HEADER
# ==========================================================

st.title("🎓 AI Academic & Scholarship Assistant")

st.write(
    """
    Your AI-powered international Master's admission assistant.

    Upload your CV, select a country, discover scholarships,
    explore universities, research admission requirements,
    find relevant researchers, and prepare academic emails.
    """
)

st.divider()


# ==========================================================
# SIDEBAR
# ==========================================================

st.sidebar.title("Academic Assistant")

st.sidebar.markdown(
    """
    ### Workflow

    1. Upload CV
    2. Analyze academic profile
    3. Select country
    4. Search scholarships
    5. Discover universities
    6. Research admission requirements
    7. Find researchers
    8. Match researchers with CV
    9. Generate Gmail drafts
    """
)

st.sidebar.divider()

st.sidebar.caption(
    "Emails are saved as drafts only. "
    "The application never sends emails automatically."
)


# ==========================================================
# STEP 1: UPLOAD CV
# ==========================================================

st.header("1. Upload Your CV")

uploaded_file = st.file_uploader(
    "Choose your CV PDF",
    type=["pdf"]
)


if uploaded_file:

    st.success(f"Uploaded: {uploaded_file.name}")

    if st.button(
        "Analyze My CV",
        type="primary"
    ):

        # Reset results from previous CV
        st.session_state.cv_profile = None
        st.session_state.cv_filename = None

        st.session_state.selected_country = ""

        st.session_state.scholarships = []
        st.session_state.universities = []
        st.session_state.admission_information = []

        st.session_state.professors = []

        st.session_state.academic_ready = False
        st.session_state.professor_search_ready = False

        try:

            # ------------------------------------------
            # EXTRACT PDF TEXT
            # ------------------------------------------

            with st.spinner("Reading your CV..."):

                cv_text = extract_pdf_text(uploaded_file)

                if not cv_text:
                    st.error(
                        "No readable text found in your PDF."
                    )
                    st.stop()

                cv_text = cv_text[:5000]

            # ------------------------------------------
            # ANALYZE CV
            # ------------------------------------------

            with st.spinner("Analyzing your academic profile..."):

                llm = get_llm()

                workflow = create_cv_workflow(llm)

                workflow_result = workflow.invoke({
                    "cv_text": cv_text
                })

                profile = workflow_result.get("profile", {})

                if not profile:
                    st.error(
                        "CV profile could not be generated."
                    )
                    st.stop()

                st.session_state.cv_profile = profile
                st.session_state.cv_filename = uploaded_file.name

            st.success("CV analysis completed successfully!")

        except Exception as error:

            st.error(f"CV Analysis Error: {error}")
            st.exception(error)


# ==========================================================
# STEP 2: DISPLAY CV PROFILE
# ==========================================================

if st.session_state.cv_profile:

    st.divider()

    st.header("2. Your Extracted Academic Profile")

    profile = st.session_state.cv_profile

    personal = (
    profile.get("personal_information")
    or profile.get("personal_info")
    or profile
)

    col1, col2 = st.columns(2)

    with col1:

        st.subheader("Personal Information")

        st.write(
            "**Name:**",
            personal.get("name", "Not available")
        )

        st.write(
            "**Email:**",
            personal.get("email", "Not available")
        )

        st.write(
            "**Location:**",
            personal.get("location", "Not available")
        )

    with col2:

        st.subheader("Research Interests")

        for interest in profile.get("research_interests", []):
            st.write(f"- {interest}")

    with st.expander("View Complete CV Profile"):

        st.json(profile)


# ==========================================================
# STEP 3: COUNTRY SELECTION
# ==========================================================

if st.session_state.cv_profile:

    st.divider()

    st.header("3. Select Your Target Country")

    st.write(
        """
        Select one country at a time. The assistant will search
        for scholarships and relevant universities in that country.
        You can repeat the process for another country later.
        """
    )

    selected_country = st.selectbox(
        "Target country",
        COUNTRIES,
        index=(
            COUNTRIES.index(st.session_state.selected_country)
            if st.session_state.selected_country in COUNTRIES
            else 0
        ),
        key="country_selector"
    )

    if st.button(
        "Search Scholarships and Universities",
        type="primary"
    ):

        st.session_state.selected_country = selected_country

        # Clear results from previous country
        st.session_state.scholarships = []
        st.session_state.universities = []
        st.session_state.admission_information = []
        st.session_state.professors = []

        st.session_state.academic_ready = False
        st.session_state.professor_search_ready = False

        profile = st.session_state.cv_profile

        interests = profile.get(
            "research_interests",
            []
        )

        # ------------------------------------------
        # SCHOLARSHIP SEARCH
        # ------------------------------------------

        try:

            with st.spinner(
                f"Searching scholarships in {selected_country}..."
            ):

                scholarships = search_scholarships(
                    llm=get_llm(),
                    country=selected_country,
                    profile=profile,
                    max_results=8
)

                st.session_state.scholarships = scholarships

        except Exception as error:

            st.warning(
                f"Scholarship search failed: {error}"
            )

        # ------------------------------------------
        # UNIVERSITY DISCOVERY
        # ------------------------------------------

        try:

            with st.spinner(
                f"Discovering universities in {selected_country}..."
            ):

                universities = discover_universities(
                    llm=None,
                    profile=profile,
                    country=selected_country,
                    max_universities=8
                )

                st.session_state.universities = universities

        except Exception as error:

            st.warning(
                f"University search failed: {error}"
            )

        if (
            st.session_state.scholarships
            or st.session_state.universities
        ):

            st.session_state.academic_ready = True

            st.success(
                f"Search completed for {selected_country}."
            )

        else:

            st.warning(
                "No results were returned. "
                "Try again or select another country."
            )


# ==========================================================
# STEP 4: SCHOLARSHIP RESULTS
# ==========================================================


if st.session_state.academic_ready:

    st.divider()

    st.header("4. AI Scholarship Analysis")

    scholarships = st.session_state.scholarships

    if scholarships:

        st.success(
            f"Analyzed {len(scholarships)} scholarship opportunities."
        )

        for index, scholarship in enumerate(
            scholarships,
            start=1
        ):

            with st.expander(
                f"{index}. {scholarship.get('name', 'Scholarship')}",
                expanded=False
            ):

                st.write(
                    "**Provider:**",
                    scholarship.get("provider", "")
                )

                st.write(
                    "**Funding Category:**",
                    scholarship.get("funding_category", "")
                )

                st.write(
                    "**Tuition Coverage:**",
                    scholarship.get("tuition_coverage", "")
                )

                st.write(
                    "**Monthly Stipend:**",
                    scholarship.get("monthly_stipend", "")
                )

                st.write(
                    "**Accommodation:**",
                    scholarship.get("accommodation", "")
                )

                st.write(
                    "**Travel Benefits:**",
                    scholarship.get("travel_benefits", "")
                )

                st.write(
                    "**Eligible Nationalities:**",
                    scholarship.get("eligible_nationalities", "")
                )

                st.write(
                    "**Pakistani Applicant Eligibility:**",
                    scholarship.get(
                        "pakistani_applicant_eligibility", ""
                    )
                )

                st.write(
                    "**Academic Requirements:**",
                    scholarship.get("academic_requirements", "")
                )

                st.write(
                    "**Minimum CGPA:**",
                    scholarship.get("minimum_cgpa", "")
                )

                st.write(
                    "**Application Deadline:**",
                    scholarship.get("application_deadline", "")
                )

                st.write(
                    "**Required Documents:**",
                    scholarship.get("required_documents", [])
                )

                st.write(
                    "**Application Process:**",
                    scholarship.get("application_process", "")
                )

                st.divider()

                st.subheader("CV Matching")

                matching = scholarship.get("cv_match", {})

                st.write(
                    "**Eligibility Assessment:**",
                    matching.get("eligibility_status", "")
                )

                st.write(
                    "**Matching Qualifications:**",
                    matching.get("matching_qualifications", [])
                )

                st.write(
                    "**Missing Requirements:**",
                    matching.get("missing_requirements", [])
                )

                st.write(
                    "**Assessment:**",
                    matching.get("match_assessment", "")
                )

                st.divider()

                st.write(
                    "**Evidence:**",
                    scholarship.get("evidence_summary", "")
                )

                source_url = scholarship.get("source_url", "")

                if source_url:
                    st.markdown(
                        f"[Open source website]({source_url})"
                    )

                st.caption(
                    scholarship.get("verification_status", "")
                )

    else:

        st.info(
            "No scholarship opportunities were extracted. "
            "Try another country or run the search again."
        )


# ==========================================================
# STEP 5: UNIVERSITY RESULTS
# ==========================================================

if st.session_state.academic_ready:

    st.divider()

    st.header(
        f"5. Universities in {st.session_state.selected_country}"
    )

    universities = st.session_state.universities

    if universities:

        st.success(
            f"Found {len(universities)} university-related search results."
        )

        st.caption(
            "Some search results may be program pages or university "
            "directories rather than university homepages. Verify "
            "the institution and Master's program on its official website."
        )

        for index, university in enumerate(
            universities,
            start=1
        ):

            university_name = university.get(
                "university_name",
                "University search result"
            )

            with st.expander(
                f"{index}. {university_name}"
            ):

                st.write(
                    "**Country:**",
                    university.get("country", "")
                )

                st.write(
                    "**Research Areas:**",
                    university.get("research_areas", [])
                )

                st.write(
                    "**Potentially Relevant Projects:**",
                    university.get("matching_projects", [])
                )

                st.write(
                    "**Relevance:**",
                    university.get("relevance_reason", "")
                )

                st.write(
                    university.get("source_information", "")
                )

                st.write(
                    "**Verification:**",
                    university.get(
                        "verification_status",
                        "Needs verification"
                    )
                )

                source_url = university.get("source_url", "")

                if source_url:

                    st.markdown(
                        f"[Open university/program source]({source_url})"
                    )

    else:

        st.info(
            "No university search results were found."
        )


# ==========================================================
# STEP 6: UNIVERSITY ADMISSION INFORMATION
# ==========================================================

if (
    st.session_state.academic_ready
    and st.session_state.universities
):

    st.divider()

    st.header("6. Research University Admission Requirements")

    st.write(
        """
        Select a university search result, confirm its actual name,
        and research its Master's admission and funding information.
        """
    )

    university_options = {}

    for index, university in enumerate(
        st.session_state.universities
    ):

        title = university.get(
            "university_name",
            f"Search result {index + 1}"
        )

        label = f"{index + 1}. {title}"

        university_options[label] = university

    selected_university_label = st.selectbox(
        "Select a university search result",
        list(university_options.keys()),
        key="admission_university_selector"
    )

    selected_university_record = university_options[
        selected_university_label
    ]

    default_university_name = selected_university_record.get(
        "university_name",
        ""
    )

    university_name = st.text_input(
        "Confirm or enter the actual university name",
        value=default_university_name,
        key="admission_university_name"
    )

    program_name = st.text_input(
        "Master's program",
        value="Master's in Computer Science / Artificial Intelligence",
        key="admission_program_name"
    )

    if st.button(
        "Research Admission Requirements",
        type="primary"
    ):

        if not university_name.strip():

            st.warning("Enter a university name.")

        else:

            try:

                with st.spinner(
                    f"Researching admission at {university_name}..."
                ):

                    admission_results = search_admission_information(
                        country=st.session_state.selected_country,
                        university=university_name.strip(),
                        program=program_name.strip(),
                        max_results=3
                    )

                    st.session_state.admission_information = (
                        admission_results
                    )

                    st.session_state.admission_university = (
                        university_name.strip()
                    )

                st.success(
                    "Admission information search completed."
                )

            except Exception as error:

                st.error(
                    f"Admission search failed: {error}"
                )


# ==========================================================
# DISPLAY ADMISSION INFORMATION
# ==========================================================

if st.session_state.admission_information:

    st.subheader("Admission Research Results")

    st.caption(
        "Review the official university pages. Search snippets "
        "may not contain all fees, eligibility rules or deadlines."
    )

    for index, result in enumerate(
        st.session_state.admission_information,
        start=1
    ):

        with st.expander(
            f"{index}. {result.get('title', 'Admission information')}"
        ):

            st.write(
                result.get("information", "")
            )

            st.write(
                "**University:**",
                result.get("university", "")
            )

            st.write(
                "**Program:**",
                result.get("program", "")
            )

            source_url = result.get("source_url", "")

            if source_url:

                st.markdown(
                    f"[Open official/source page]({source_url})"
                )

            st.caption(
                result.get(
                    "verification_status",
                    "Needs verification"
                )
            )


# ==========================================================
# STEP 7: PROFESSOR / RESEARCHER SEARCH
# ==========================================================

if st.session_state.academic_ready:

    st.divider()

    st.header("7. Find Researchers at a University")

    st.write(
        """
        Search for researchers at a selected university using
        your CV research interests.
        """
    )

    researcher_university = st.text_input(
        "University name for researcher search",
        value=st.session_state.get(
            "admission_university",
            ""
        ),
        key="researcher_university_input"
    )

    profile = st.session_state.cv_profile

    research_interests = profile.get(
        "research_interests",
        []
    )

    if isinstance(research_interests, list):

        default_research_area = ", ".join(
            str(item) for item in research_interests[:4]
        )

    else:

        default_research_area = str(research_interests)

    if not default_research_area:

        default_research_area = (
            "Computer Science, Artificial Intelligence, "
            "Software Engineering"
        )

    research_area = st.text_input(
        "Research areas",
        value=default_research_area,
        key="research_area_input"
    )

    if st.button(
        "Search Researchers",
        type="primary"
    ):

        if not researcher_university.strip():

            st.warning(
                "Enter the university name first."
            )

        else:

            st.session_state.professors = []
            st.session_state.professor_search_ready = False

            try:

                with st.spinner(
                    f"Searching researchers at {researcher_university}..."
                ):

                    researchers = search_professors(
                        university=researcher_university.strip(),
                        research_area=research_area,
                        max_results=3
                    )

                    all_researchers = []

                    for researcher in researchers:

                        researcher["university"] = (
                            researcher_university.strip()
                        )

                        all_researchers.append(researcher)

                if not all_researchers:

                    st.warning(
                        "No researcher search results were found."
                    )

                else:

                    with st.spinner(
                        "Matching researchers with your CV..."
                    ):

                        llm = get_llm()

                        matched_result = match_professors(
                            llm=llm,
                            profile=profile,
                            professors=all_researchers,
                            research_interests=research_interests
                        )

                        matched_researchers = (
                            normalize_professor_results(
                                matched_result
                            )
                        )

                        st.session_state.professors = (
                            matched_researchers
                        )

                        st.session_state.professor_search_ready = True

                    st.success(
                        "Researcher matching completed."
                    )

            except Exception as error:

                st.error(
                    f"Researcher search or matching failed: {error}"
                )

                st.exception(error)


# ==========================================================
# STEP 8: DISPLAY MATCHED RESEARCHERS
# ==========================================================

if st.session_state.professor_search_ready:

    st.divider()

    st.header("8. Matched Researchers")

    professors = st.session_state.professors

    if professors:

        professor_options = {}

        for index, professor in enumerate(professors):

            name = get_professor_name(professor)

            university = get_professor_university(professor)

            label = f"{name} — {university}"

            # Prevent duplicate labels
            if label in professor_options:
                label = f"{label} ({index + 1})"

            professor_options[label] = index

            analysis = get_analysis(professor)

            with st.expander(label):

                st.write(
                    "**Research Match Score:**",
                    analysis.get(
                        "research_match_score",
                        "Not available"
                    )
                )

                st.write(
                    "**Research Alignment:**",
                    analysis.get(
                        "research_alignment",
                        "Not available"
                    )
                )

                st.write(
                    "**Matching Research Areas:**",
                    analysis.get(
                        "matching_research_areas",
                        []
                    )
                )

                st.write(
                    "**Relevant Candidate Projects:**",
                    analysis.get(
                        "relevant_candidate_projects",
                        []
                    )
                )

                st.write(
                    "**Relevant Candidate Skills:**",
                    analysis.get(
                        "relevant_candidate_skills",
                        []
                    )
                )

                st.write(
                    "**Potential Collaboration Ideas:**",
                    analysis.get(
                        "potential_collaboration_ideas",
                        []
                    )
                )

                st.write(
                    "**Research Gaps:**",
                    analysis.get(
                        "research_gaps",
                        []
                    )
                )

                st.write(
                    "**Academic Position Assessment:**",
                    analysis.get(
                        "academic_position_assessment",
                        "Not confirmed"
                    )
                )

                st.write(
                    "**University Verification:**",
                    analysis.get(
                        "university_verification_assessment",
                        "Not confirmed"
                    )
                )

                st.write(
                    "**Recommendation:**",
                    analysis.get(
                        "recommendation",
                        "Needs further review"
                    )
                )

                email = get_professor_email(professor)

                st.write(
                    "**Official Email:**",
                    email if email else "Not available"
                )

                st.write(
                    "**Email Verification:**",
                    professor.get(
                        "email_verification",
                        "Not verified"
                    )
                )

                st.write(
                    "**Supervision Status:**",
                    professor.get(
                        "supervision_status",
                        "Not confirmed"
                    )
                )

                source_url = professor.get("source_url", "")

                if source_url:

                    st.markdown(
                        f"[Open researcher source]({source_url})"
                    )

        # ------------------------------------------
        # PROFESSOR SELECTION
        # ------------------------------------------

        st.divider()

        st.subheader("Select Researchers for Academic Emails")

        selected_labels = st.multiselect(
            "Choose researchers",
            options=list(professor_options.keys()),
            key="selected_researchers"
        )

        selected_professors = [
            professors[professor_options[label]]
            for label in selected_labels
        ]

        manually_verified = st.checkbox(
            "I have personally checked the selected recipient "
            "email addresses against official university sources.",
            key="email_verification_confirmation"
        )

        # ------------------------------------------
        # EMAIL GENERATION AND GMAIL DRAFTS
        # ------------------------------------------

        st.subheader("Generate Academic Emails")

        if st.button(
            "Generate Emails and Save to Gmail Drafts",
            type="primary",
            disabled=not selected_professors
        ):

            if not manually_verified:

                st.warning(
                    "Please confirm that you personally verified "
                    "the email addresses before creating drafts."
                )

            else:

                try:

                    gmail_service = get_gmail_service()

                    llm = get_llm()

                    successful_drafts = 0

                    for index, professor in enumerate(
                        selected_professors,
                        start=1
                    ):

                        professor_name = get_professor_name(
                            professor
                        )

                        with st.spinner(
                            f"Generating email for {professor_name}..."
                        ):

                            email_data = generate_professor_email(
                                llm=llm,
                                profile=st.session_state.cv_profile,
                                professor=professor
                            )

                        # Only use an address explicitly found
                        # in the researcher data or email result.
                        recipient = (
                            email_data.get("recipient")
                            or get_professor_email(professor)
                        ).strip()

                        subject = email_data.get(
                            "subject",
                            ""
                        ).strip()

                        body = email_data.get(
                            "email_body",
                            ""
                        ).strip()

                        if not is_valid_email(recipient):

                            st.warning(
                                f"Skipped {professor_name}: "
                                "no valid, explicitly available email "
                                "address was found. Do not guess it."
                            )

                            continue

                        if not subject or not body:

                            st.warning(
                                f"Email generation failed for "
                                f"{professor_name}."
                            )

                            continue

                        # Create a Gmail draft only.
                        draft = create_gmail_draft(
                            service=gmail_service,
                            recipient=recipient,
                            subject=subject,
                            body=body
                        )

                        successful_drafts += 1

                        st.success(
                            f"Gmail draft created for {professor_name}."
                        )

                        with st.expander(
                            f"Email Preview: {professor_name}"
                        ):

                            st.write("**To:**", recipient)

                            st.write("**Subject:**", subject)

                            st.text_area(
                                "Email body",
                                value=body,
                                height=250,
                                key=f"email_preview_{index}"
                            )

                            st.write(
                                "**Draft ID:**",
                                draft.get("id", "")
                            )

                            st.write(
                                "**Personalization reason:**",
                                email_data.get(
                                    "personalization_reason",
                                    ""
                                )
                            )

                            source_url = email_data.get(
                                "source_url",
                                ""
                            )

                            if source_url:

                                st.markdown(
                                    f"[Researcher source]({source_url})"
                                )

                    st.success(
                        f"Created {successful_drafts} Gmail drafts."
                    )

                    st.info(
                        "Open Gmail Drafts, review each message, "
                        "and send manually if you approve it."
                    )

                except Exception as error:

                    st.error(
                        f"Email or Gmail error: {error}"
                    )

                    st.exception(error)

    else:

        st.info("No matched researchers are available.")


# ==========================================================
# GMAIL CONNECTION
# ==========================================================

st.divider()

st.header("9. Gmail Integration")

st.write(
    "Connect Gmail to save professor outreach emails as drafts."
)

if st.button("Connect Gmail"):

    try:

        service = get_gmail_service()

        st.success(
            "Gmail connected successfully!"
        )

    except Exception as error:

        st.error(
            f"Gmail connection failed: {error}"
        )


# ==========================================================
# FOOTER
# ==========================================================

st.divider()

st.caption(
    "AI Academic & Scholarship Assistant | "
    "Streamlit + LangGraph + Groq + Tavily + Gmail API"
)
