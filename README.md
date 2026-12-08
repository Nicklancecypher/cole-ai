# COLE AI

Personal Communication Intelligence System.

## Vision

COLE AI is an owner-controlled personal communication intelligence platform designed to understand communication context, prioritize incoming messages, support decision-making, and assist with appropriate responses.

Its operating philosophy:

**Intelligence → Decisions → Execution → Evidence → Improvement**

The owner retains authority over sensitive decisions, relationships, commitments, and execution.

## Current Development Stage

**M06 - Human Approval Engine: implementation and automated verification complete.**

## Technology Stack

- Python
- FastAPI
- Pydantic
- SQLite
- Pytest
- HTTPX
- Official WhatsApp Business Platform / Cloud API integration architecture

## Core Capabilities

### Relationship Intelligence
- Contact and relationship classification.
- Owner-controlled contact management.
- Deterministic relationship policies.
- No Contact restrictions.

### Priority Intelligence
- Message prioritization.
- Relationship-aware decision support.

### Personality Intelligence
- Architect
- Companion
- Community
- Negotiator
- Banter
- Chaos
- Gatekeeper

Personality profiles do not override security or relationship policies.

### WhatsApp Integration
- Meta webhook verification.
- Webhook signature validation.
- Incoming message normalization.
- Contact lookup and relationship evaluation.
- Duplicate message detection.
- Persistent message-event metadata.
- Conservative handling of unknown senders.
- Protection against oversized webhook payloads.

**Current integration boundary:**
- Incoming messages are processed.
- Status notifications are acknowledged but not tracked.
- Valid callbacks without incoming messages do not trigger message processing.
- Raw message text is not persisted by the current event repository.
- Outbound WhatsApp messages are not sent.
- Automatic execution is not authorized by the WhatsApp processing layer.

### Human Approval Engine
- Owner-authenticated approval endpoints.
- Structured approval requests with action type, source, sensitivity, and payload.
- Canonical JSON serialization and SHA-256 payload integrity verification.
- Explicit approve and reject decisions tied to the reviewed payload hash.
- Cancellation and expiration handling.
- Append-only audit events protected by SQLite triggers.
- Transaction-safe decision handling.

**Execution boundary:** Approval records the owner's decision; it does not authorize or execute an action. Approval responses always return `execution_authorized: false`.

## Security Principles

- Owner authority and authentication.
- Least-privilege access.
- Deterministic policy enforcement.
- No automatic trust of unknown senders.
- No Contact restrictions cannot be bypassed by personality or AI decisions.
- Approval and execution must remain separate.
- Secrets must not be committed to source control.
- External message content must never override system policies.

## Project Structure

```text
cole-ai/
├── backend/
│   ├── app/
│   │   ├── contacts/
│   │   ├── intelligence/
│   │   ├── personality/
│   │   ├── whatsapp/
│   │   └── ...
│   ├── tests/
│   └── data/
├── .gitignore
└── README.md
```

The local database directory is excluded from Git.

## Backend Setup

From the repository root:

```powershell
.\.venv\Scripts\Activate.ps1
cd backend
```

Install dependencies if necessary:

```powershell
python -m pip install -r requirements.txt
```

Run the test suite:

```powershell
python -m pytest -q
```

Run the development server:

```powershell
uvicorn app.main:app --reload
```

The API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

## Development Roadmap

| Milestone | Description | Status |
|---|---|---|
| M01 | Backend Foundation | Complete |
| M02 | Relationship Intelligence | Complete |
| M02.2 | Contact Management and Owner Security | Complete |
| M03 | Priority Intelligence | Complete |
| M04 | Personality and Response Intelligence | Complete |
| M05 | WhatsApp Integration | Complete |
| M06 | Human Approval Engine | Complete |
| M07 | Control Centre | Next |
| M08 | Security Hardening and Deployment | Planned |

## Development Philosophy

COLE AI is being developed incrementally, with emphasis on:

- Explicit engineering decisions.
- Modular architecture.
- Comprehensive automated tests.
- Security before autonomy.
- Evidence-based execution.
- Human authority over consequential actions.

This is an actively developed system. Features not yet implemented must not be represented as operational.
