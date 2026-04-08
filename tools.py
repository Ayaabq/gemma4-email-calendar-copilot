import base64
import os
import re
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.adk.tools import ToolContext
from datetime import datetime, timedelta, timezone
from google.adk.tools import ToolContext

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CREDENTIALS_FILE = os.path.join(BASE_DIR, "credentials.json")
TOKEN_FILE = os.path.join(BASE_DIR, "token.json")

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]


def _get_credentials() -> Credentials:
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w", encoding="utf-8") as token:
            token.write(creds.to_json())

    return creds


def _contains_placeholders(text: str) -> bool:
    if not text:
        return False

    placeholder_patterns = [
        r"\[.*?\]",          # [Your Name]
        r"<.*?>",            # <name>
        r"\{\{.*?\}\}",      # {{name}}
        r"\bTBD\b",
        r"\bPLACEHOLDER\b",
        r"\bYOUR NAME\b",
        r"\bRECIPIENT NAME\b",
    ]

    upper_text = text.upper()
    for pattern in placeholder_patterns:
        if re.search(pattern, text, flags=re.IGNORECASE):
            return True

    if "[YOUR NAME]" in upper_text or "[RECIPIENT NAME]" in upper_text:
        return True

    return False


def save_sender_name(sender_name: str, tool_context: ToolContext) -> dict:
    """
    Save the sender's preferred name for future emails.
    This is stored in user state.
    """
    tool_context.state["user:sender_name"] = sender_name.strip()
    return {
        "status": "success",
        "message": f"Saved sender name as: {sender_name.strip()}",
        "sender_name": sender_name.strip(),
    }


def get_sender_name(tool_context: ToolContext) -> dict:
    """
    Return the saved sender name from user state, if available.
    """
    sender_name = tool_context.state.get("user:sender_name")
    if sender_name:
        return {
            "status": "success",
            "sender_name": sender_name,
        }
    return {
        "status": "missing",
        "message": "No sender name is saved yet.",
    }


def create_gmail_draft(
    to: str,
    subject: str,
    body: str,
    tool_context: ToolContext,
) -> dict:
    """
    Create a Gmail draft email.
    'to' can be a single email or multiple emails separated by commas.
    Saves the draft details into session state for later review/send.
    """
    sender_name = tool_context.state.get("user:sender_name")

    final_body = body.strip()

    # If the body still has [Your Name] and we know the sender name, replace it.
    if sender_name:
        final_body = final_body.replace("[Your Name]", sender_name)

        # If the email ends without a signature, add one.
        if sender_name not in final_body and "Best regards" in final_body:
            pass
    else:
        # We do not block draft creation if sender name is missing.
        # But we keep track of it for validation before send.
        pass

    creds = _get_credentials()
    service = build("gmail", "v1", credentials=creds)

    message = MIMEText(final_body)
    message["to"] = to
    message["subject"] = subject

    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
    draft_body = {"message": {"raw": raw_message}}

    draft = service.users().drafts().create(userId="me", body=draft_body).execute()

    draft_id = draft.get("id")

    # Session state for current draft flow
    tool_context.state["last_draft_id"] = draft_id
    tool_context.state["last_draft_to"] = to
    tool_context.state["last_draft_subject"] = subject
    tool_context.state["last_draft_body"] = final_body
    tool_context.state["pending_approval"] = True

    return {
        "status": "success",
        "message": "Draft created successfully.",
        "draft_id": draft_id,
        "to": to,
        "subject": subject,
        "body": final_body,
        "sender_name_used": sender_name,
        "pending_approval": True,
    }


def send_gmail_draft(
    draft_id: Optional[str] = None,
    tool_context: Optional[ToolContext] = None,
) -> dict:
    """
    Send an existing Gmail draft.
    If draft_id is not provided, use the last draft stored in session state.
    Blocks sending if unresolved placeholders remain in the last draft body.
    """
    if tool_context is None:
        return {
            "status": "error",
            "message": "Tool context is required.",
        }

    actual_draft_id = draft_id or tool_context.state.get("last_draft_id")
    last_body = tool_context.state.get("last_draft_body", "")
    pending_approval = tool_context.state.get("pending_approval", False)

    if not actual_draft_id:
        return {
            "status": "error",
            "message": "No draft_id was provided and no last draft exists in session state.",
        }

    if not pending_approval and not draft_id:
        return {
            "status": "error",
            "message": "There is no pending draft awaiting approval in this session.",
        }

    if _contains_placeholders(last_body):
        return {
            "status": "blocked",
            "message": "This draft still contains unresolved placeholders and cannot be sent yet.",
            "body": last_body,
        }

    creds = _get_credentials()
    service = build("gmail", "v1", credentials=creds)

    sent_message = service.users().drafts().send(
        userId="me",
        body={"id": actual_draft_id},
    ).execute()

    tool_context.state["pending_approval"] = False
    tool_context.state["last_sent_message_id"] = sent_message.get("id")
    tool_context.state["last_sent_thread_id"] = sent_message.get("threadId")

    return {
        "status": "success",
        "message": "Draft sent successfully.",
        "draft_id": actual_draft_id,
        "message_id": sent_message.get("id"),
        "thread_id": sent_message.get("threadId"),
    }

def create_calendar_event(
    title: str,
    start_iso: str,
    duration_minutes: int,
    attendee_email: Optional[str] = None,
    description: Optional[str] = None,
) -> dict:
    """
    Create a Google Calendar event.
    Example start_iso: 2026-04-10T15:00:00
    If no timezone is provided, local timezone is applied automatically.
    """
    creds = _get_credentials()
    service = build("calendar", "v3", credentials=creds)

    start_dt = datetime.fromisoformat(start_iso)

    # If the datetime is naive (no timezone), apply local timezone
    if start_dt.tzinfo is None:
        local_tz = datetime.now().astimezone().tzinfo
        start_dt = start_dt.replace(tzinfo=local_tz)

    end_dt = start_dt + timedelta(minutes=duration_minutes)

    event = {
        "summary": title,
        "description": description or "",
        "start": {"dateTime": start_dt.isoformat()},
        "end": {"dateTime": end_dt.isoformat()},
    }

    if attendee_email:
        attendees = [email.strip() for email in attendee_email.split(",") if email.strip()]
        event["attendees"] = [{"email": email} for email in attendees]

    created_event = service.events().insert(calendarId="primary", body=event).execute()

    return {
        "status": "success",
        "message": "Calendar event created successfully.",
        "event_id": created_event.get("id"),
        "html_link": created_event.get("htmlLink"),
        "title": created_event.get("summary"),
        "start": created_event.get("start", {}).get("dateTime"),
        "end": created_event.get("end", {}).get("dateTime"),
    }
def update_last_draft_with_sender_name(tool_context: ToolContext) -> dict:
    """
    Create a corrected new draft by replacing sender-name placeholders
    in the last draft body using the saved user sender name.
    """
    sender_name = tool_context.state.get("user:sender_name")
    last_to = tool_context.state.get("last_draft_to")
    last_subject = tool_context.state.get("last_draft_subject")
    last_body = tool_context.state.get("last_draft_body")

    if not sender_name:
        return {
            "status": "error",
            "message": "No sender name is saved yet.",
        }

    if not last_to or not last_subject or not last_body:
        return {
            "status": "error",
            "message": "No previous draft is available in session state.",
        }

    updated_body = last_body
    placeholders = [
        "[myName]",
        "[MyName]",
        "[MYNAME]",
        "[Your Name]",
        "[your name]",
        "[YOUR NAME]",
    ]

    for placeholder in placeholders:
        updated_body = updated_body.replace(placeholder, sender_name)

    creds = _get_credentials()
    service = build("gmail", "v1", credentials=creds)

    message = MIMEText(updated_body)
    message["to"] = last_to
    message["subject"] = last_subject

    raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
    draft_body = {"message": {"raw": raw_message}}

    new_draft = service.users().drafts().create(userId="me", body=draft_body).execute()
    new_draft_id = new_draft.get("id")

    tool_context.state["last_draft_id"] = new_draft_id
    tool_context.state["last_draft_body"] = updated_body
    tool_context.state["pending_approval"] = True

    return {
        "status": "success",
        "message": "A corrected draft has been created with the sender name applied.",
        "draft_id": new_draft_id,
        "to": last_to,
        "subject": last_subject,
        "body": updated_body,
        "sender_name_used": sender_name,
    }

def list_todays_emails(max_results: int = 10, tool_context: ToolContext = None) -> dict:
    """
    List today's emails from Gmail.
    Uses Gmail search query for today's messages.
    """
    creds = _get_credentials()
    service = build("gmail", "v1", credentials=creds)

    today = datetime.now().date().isoformat()
    query = f"after:{today}"

    response = service.users().messages().list(
        userId="me",
        q=query,
        maxResults=max_results,
    ).execute()

    messages = response.get("messages", [])
    if not messages:
        return {
            "status": "success",
            "message": "No emails found for today.",
            "emails": [],
        }

    results = []
    for msg in messages:
        msg_data = service.users().messages().get(
            userId="me",
            id=msg["id"],
            format="metadata",
            metadataHeaders=["From", "Subject", "Date"],
        ).execute()

        headers = {h["name"]: h["value"] for h in msg_data.get("payload", {}).get("headers", [])}

        results.append({
            "message_id": msg_data.get("id"),
            "thread_id": msg_data.get("threadId"),
            "from": headers.get("From", ""),
            "subject": headers.get("Subject", "(No subject)"),
            "date": headers.get("Date", ""),
            "snippet": msg_data.get("snippet", ""),
        })

    if tool_context is not None:
        tool_context.state["last_email_list_count"] = len(results)

    return {
        "status": "success",
        "message": f"Found {len(results)} emails for today.",
        "emails": results,
    }


def list_todays_events(max_results: int = 10, tool_context: ToolContext = None) -> dict:
    """
    List today's calendar events from the primary calendar.
    """
    creds = _get_credentials()
    service = build("calendar", "v3", credentials=creds)

    now = datetime.now().astimezone()
    start_of_day = datetime(now.year, now.month, now.day, 0, 0, 0, tzinfo=now.tzinfo)
    end_of_day = start_of_day + timedelta(days=1)

    response = service.events().list(
        calendarId="primary",
        timeMin=start_of_day.isoformat(),
        timeMax=end_of_day.isoformat(),
        singleEvents=True,
        orderBy="startTime",
        maxResults=max_results,
    ).execute()

    events = response.get("items", [])
    if not events:
        return {
            "status": "success",
            "message": "No calendar events found for today.",
            "events": [],
        }

    results = []
    for event in events:
        start = event.get("start", {}).get("dateTime") or event.get("start", {}).get("date")
        end = event.get("end", {}).get("dateTime") or event.get("end", {}).get("date")

        attendees = []
        for attendee in event.get("attendees", []):
            if "email" in attendee:
                attendees.append(attendee["email"])

        results.append({
            "event_id": event.get("id"),
            "title": event.get("summary", "(No title)"),
            "start": start,
            "end": end,
            "description": event.get("description", ""),
            "attendees": attendees,
            "html_link": event.get("htmlLink", ""),
        })

    if tool_context is not None:
        tool_context.state["last_event_list_count"] = len(results)

    return {
        "status": "success",
        "message": f"Found {len(results)} calendar events for today.",
        "events": results,
    }
