from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from .tools import (
    create_calendar_event,
    create_gmail_draft,
    send_gmail_draft,
    save_sender_name,
    get_sender_name,
    update_last_draft_with_sender_name,
    list_todays_emails,
    list_todays_events,
)
from .prompts import get_email_calendar_instruction

root_agent = LlmAgent(
    model=LiteLlm(model="ollama_chat/gemma4:e4b"),
    name="email_calendar_copilot",
    description="An AI copilot that drafts emails, sends approved drafts, and creates calendar events.",
    tools=[
    save_sender_name,
    get_sender_name,
    create_gmail_draft,
    update_last_draft_with_sender_name,
    send_gmail_draft,
    list_todays_emails,
    list_todays_events,
    create_calendar_event,
],
    instruction=get_email_calendar_instruction(),
)
