# Gemma 4 Email & Calendar Copilot

A local AI agent built with **Gemma 4**, **Google ADK**, and **Ollama** to handle practical email and calendar workflows.

## Overview

This project explores how a local model can be used in a real workflow-oriented agent, rather than only for text generation.

The prototype can:
- read today’s emails
- create and review Gmail drafts
- send emails after approval
- check today’s calendar events
- create new calendar events

The goal was to test whether a **local AI agent** running on a constrained machine can still support useful, action-oriented workflows.

## Features

- Local inference with **Gemma 4**
- Agent orchestration with **Google ADK**
- Gmail draft creation
- Draft review and approval flow
- Sending emails only after explicit confirmation
- Reading today’s emails
- Reading today’s calendar events
- Creating calendar events
- Session and user state handling with ADK
- Basic guardrails to prevent sending incomplete drafts

## Tech Stack

- **Gemma 4**
- **Ollama**
- **Google ADK**
- **Python 3.11**
- **LiteLLM**
- **Gmail API**
- **Google Calendar API**
- **OAuth 2.0**

## Project Structure

```bash
gemma_email_calendar_agent/
├── __init__.py
├── agent.py
├── tools.py
├── prompts.py
├── requirements.txt
├── .env.example
└── README.md
```

## Example Workflow

A typical email workflow looks like this:

1. Create a Gmail draft
2. Review the generated content
3. Detect unresolved placeholders
4. Save sender name in state
5. Regenerate a corrected draft
6. Send only after explicit approval

## How It Works

### Local Model Inference
The model runs locally through Ollama, allowing the agent to perform inference on-device.

### Agent Layer
The agent is built with Google ADK and uses tools for:
- email drafting
- sending approved drafts
- checking inbox
- checking calendar
- creating events

### State Management
The project uses ADK session state and user state to manage multi-step workflows. Examples:
- saved sender name
- last created draft
- pending approval state

### Guardrails
A simple validation layer prevents sending drafts that still contain unresolved placeholders such as:
- `[myName]`
- `[Your Name]`

## Setup

### 1. Clone the repository
```bash
git clone <your-repo-url>
cd gemma4-email-calendar-copilot
```

### 2. Create and activate a virtual environment
```bash
python -m venv .venv
# On Windows:
.venv\Scripts\activate
# On Mac/Linux:
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run Ollama and pull the model
```bash
ollama pull gemma4:e4b
```

### 5. Configure Google OAuth credentials
Create a Google Cloud project and enable:
- Gmail API
- Google Calendar API

Then create a Desktop OAuth Client and place the downloaded file as:
`credentials.json`
inside the project folder.

### 6. Add environment variables
Create a local `.env` file if needed.

### 7. Run the ADK web interface
```bash
adk web
```

## Security Note

This repository does not include:
- `credentials.json`
- `token.json`
- `.env`
- any API keys or secrets

These files must remain local and should never be committed.

## Current Scope

This is a prototype / demo project intended for experimentation and local testing. It is not production-ready.

### Limitations
- OAuth credentials must be configured manually.
- Some workflows are intentionally simplified.
- Calendar/event handling may need additional validation depending on locale and timezone.
- This project is designed as a prototype, not a production deployment.

## Demo Scenarios

Possible demo scenarios include:
- Show me today’s emails
- Check my calendar for today
- Create a Gmail draft
- Review and approve a draft
- Send the approved draft
- Create a calendar event

## Future Improvements

Possible next steps:
- richer email history handling
- better calendar negotiation workflows
- invitation parsing
- improved contact management
- cleaner UI layer
- multi-agent orchestration
- stronger validation and policy guardrails

## Disclaimer
This project is designed as a prototype, not a production deployment. Use at your own risk.ؤي
