
import base64
from email.mime.text import MIMEText
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


BASE_DIR = Path(__file__).resolve().parents[2]

CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"

# Minimum permission needed to create Gmail drafts.
SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose"
]


def get_gmail_service():
    """
    Authenticate the user and return the Gmail API service.

    The first run opens a Google sign-in and consent page.
    The OAuth token is saved locally for later use.
    """

    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            "credentials.json not found in the project root. "
            "Download OAuth credentials from Google Cloud Console."
        )

    credentials = None

    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE),
            SCOPES
        )

    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

    elif not credentials or not credentials.valid:
        flow = InstalledAppFlow.from_client_secrets_file(
            str(CREDENTIALS_FILE),
            SCOPES
        )

        credentials = flow.run_local_server(
            host="localhost",
            port=0,
            access_type="offline",
            prompt="consent"
        )

    TOKEN_FILE.write_text(
        credentials.to_json(),
        encoding="utf-8"
    )

    return build(
        "gmail",
        "v1",
        credentials=credentials
    )


def create_gmail_draft(email_draft, allow_unverified=False):
    """
    Save one email in Gmail Drafts.

    This function NEVER sends an email.

    By default, only verified recipient addresses are accepted.
    Set allow_unverified=True only after manually checking the
    recipient address and explicitly approving it.
    """

    if not isinstance(email_draft, dict):
        raise ValueError("Email draft must be a dictionary.")

    recipient = email_draft.get("recipient")
    subject = email_draft.get("subject")
    body = email_draft.get("email_body")

    if not recipient or "@" not in recipient:
        raise ValueError("A valid recipient email address is required.")

    if not subject or not subject.strip():
        raise ValueError("Email subject is required.")

    if not body or not body.strip():
        raise ValueError("Email body is required.")

    verification = str(
        email_draft.get("recipient_verification", "")
    ).strip().lower()

    if verification != "verified" and not allow_unverified:
        raise ValueError(
            "Recipient email is not verified. "
            "Verify it from an official university source first, "
            "or explicitly approve a manual override."
        )

    message = MIMEText(body, "plain", "utf-8")
    message["to"] = recipient.strip()
    message["subject"] = subject.strip()

    raw_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode("utf-8")

    service = get_gmail_service()

    result = service.users().drafts().create(
        userId="me",
        body={
            "message": {
                "raw": raw_message
            }
        }
    ).execute()

    return {
        "draft_id": result.get("id"),
        "message_id": result.get("message", {}).get("id"),
        "recipient": recipient,
        "subject": subject,
        "status": "Saved in Gmail Drafts"
    }


def create_multiple_gmail_drafts(
    email_drafts,
    approved_recipients=None
):
    """
    Create separate Gmail drafts for approved recipients.

    `approved_recipients` contains addresses that the user has
    explicitly approved despite an unverified status.

    No emails are sent.
    """

    if not email_drafts:
        return []

    approved_recipients = {
        email.strip().lower()
        for email in (approved_recipients or [])
        if isinstance(email, str) and email.strip()
    }

    results = []

    for index, draft in enumerate(email_drafts, start=1):
        recipient = str(
            draft.get("recipient") or ""
        ).strip()

        manual_approval = (
            recipient.lower() in approved_recipients
        )

        print(
            f"Creating draft {index}/{len(email_drafts)} "
            f"for {recipient or 'unknown recipient'}..."
        )

        try:
            result = create_gmail_draft(
                email_draft=draft,
                allow_unverified=manual_approval
            )

            results.append({
                **result,
                "success": True
            })

        except Exception as error:
            results.append({
                "recipient": recipient,
                "subject": draft.get("subject", ""),
                "success": False,
                "error": str(error)
            })

    return results
