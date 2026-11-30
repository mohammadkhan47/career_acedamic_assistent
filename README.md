# career_acedamic_assistent
# AI Academic & Scholarship Assistant

An AI-powered academic and scholarship assistant that helps students explore international Master's opportunities based on their academic background, skills, and CV.

## 🚀 Live Application

**Try the application here:**

[AI Academic & Scholarship Assistant](https://careeracedamicassistent-5edlvx6nfgz5vcyhwetslm.streamlit.app/)

## ✨ Features

- **CV Analysis:** Upload your CV in PDF format and extract your academic and professional profile.
- **Country-Based Scholarship Search:** Explore scholarship opportunities in your selected country.
- **University & Program Discovery:** Find relevant universities and Master's degree programs.
- **Scholarship Information:** Explore funding options, eligibility requirements, and application details.
- **Admission Guidance:** Understand admission requirements, documents, application steps, and visa preparation.
- **Professor Discovery:** Find relevant researchers, research interests, and publicly listed institutional email addresses.
- **CV Matching:** Identify opportunities that match your academic background and experience.
- **Email Draft Generation:** Generate personalized professor outreach emails and save them to Gmail Drafts for review.

## 🛠️ Technology Stack

- Python
- Streamlit
- LangChain
- LangGraph
- Groq API
- Tavily Search API
- Google Gmail API
- PyPDF

## ⚙️ Run Locally

1. Clone the repository:

   ```bash
   git clone https://github.com/mohammadkhan47/career_acedamic_assistent.git
   ```

2. Open the project directory:

   ```bash
   cd career_acedamic_assistent
   ```

3. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   ```

   Windows PowerShell:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

4. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

5. Configure your API credentials in a `.env` file:

   ```env
   GROQ_API_KEY=your_groq_api_key
   TAVILY_API_KEY=your_tavily_api_key
   ```

6. Start the application:

   ```bash
   python -m streamlit run main.py
   ```

## 🔐 Security & Email Approval

API keys and OAuth credentials should be stored securely and must not be committed to GitHub.

Professor outreach emails are saved as Gmail drafts. The user reviews and sends them manually. The application does not automatically send emails.

## ⚠️ Important Note

Scholarship availability, eligibility criteria, deadlines, tuition fees, and admission requirements should always be confirmed using the relevant official university or scholarship website.

## 👨‍💻 Developer

**Mohammad Mehmood Khan**

GitHub: [mohammadkhan47](https://github.com/mohammadkhan47)

Project: AI Academic & Scholarship Assistant
