
import json

import streamlit as st

from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build


SCOPES = [
    "https://www.googleapis.com/auth/gmail.compose"
]


def get_oauth_config():
    try:
        config = st.secrets["google_oauth"]
    except Exception:
        raise ValueError(
            "Google OAuth configuration is missing from Streamlit Secrets."
        )

    client_id = config.get("client_id")
    client_secret = config.get("client_secret")
    redirect_uri = config.get("redirect_uri")

    if not client_id or not client_secret or not redirect_uri:
        raise ValueError(
            "Google OAuth client_id, client_secret, or redirect_uri is missing."
        )

    return {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }, redirect_uri


def create_oauth_flow(state=None):
    client_config, redirect_uri = get_oauth_config()

    flow = Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        state=state,
        redirect_uri=redirect_uri,
    )

    return flow


def get_gmail_credentials():

    credentials_data = st.session_state.get(
        "gmail_credentials"
    )

    if not credentials_data:
        return None

    # Credentials must be loaded from a dictionary.
    if isinstance(credentials_data, str):
        credentials_data = json.loads(credentials_data)

    credentials = Credentials.from_authorized_user_info(
        credentials_data,
        SCOPES,
    )

    if credentials.expired and credentials.refresh_token:

        credentials.refresh(Request())

        st.session_state.gmail_credentials = json.loads(
            credentials.to_json()
        )

    if not credentials.valid:
        st.session_state.pop("gmail_credentials", None)
        return None

    return credentials


def handle_oauth_callback():

    code = st.query_params.get("code")
    returned_state = st.query_params.get("state")

    if not code:
        return

    expected_state = st.session_state.get(
        "gmail_oauth_state"
    )

    if not expected_state or returned_state != expected_state:

        st.session_state.pop("gmail_oauth_state", None)
        st.query_params.clear()

        st.error(
            "OAuth state validation failed. Please connect Gmail again."
        )
        return

    try:

        flow = create_oauth_flow(
            state=expected_state
        )

        flow.fetch_token(code=code)

        credentials = flow.credentials

        # Store credentials as a dictionary, not a JSON string.
        st.session_state.gmail_credentials = json.loads(
            credentials.to_json()
        )

        st.session_state.pop(
            "gmail_oauth_state",
            None,
        )

        st.query_params.clear()

        st.success(
            "Gmail connected successfully!"
        )

        st.rerun()

    except Exception as error:

        st.session_state.pop(
            "gmail_oauth_state",
            None,
        )

        st.query_params.clear()

        st.error(
            f"Gmail authentication failed: {error}"
        )


def start_gmail_oauth():

    flow = create_oauth_flow()

    authorization_url, state = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true",
    )

    st.session_state.gmail_oauth_state = state

    return authorization_url


def get_gmail_service():

    credentials = get_gmail_credentials()

    if not credentials:
        return None

    return build(
        "gmail",
        "v1",
        credentials=credentials,
        cache_discovery=False,
    )


def render_gmail_connection():

    handle_oauth_callback()

    try:
        service = get_gmail_service()

        if service:
            st.success("Gmail is connected.")

            if st.button("Disconnect Gmail"):
                st.session_state.pop(
                    "gmail_credentials",
                    None,
                )

                st.session_state.pop(
                    "gmail_oauth_state",
                    None,
                )

                st.rerun()

            return service

    except Exception as error:
        st.session_state.pop(
            "gmail_credentials",
            None,
        )

        st.error(
            f"Gmail connection error: {error}"
        )

    st.info("Gmail is not connected.")

    if st.button("Connect Gmail"):

        try:
            authorization_url = start_gmail_oauth()

            st.link_button(
                "Continue with Google",
                authorization_url,
            )

        except Exception as error:
            st.error(
                f"Could not start Gmail authentication: {error}"
            )

    return None
