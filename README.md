# EmailAssist

EmailAssist is an AI-powered productivity platform that converts unstructured Gmail inbox data into structured, actionable insights such as tasks, meetings, summaries, and priority classifications.

The system integrates Google OAuth 2.0, the Gmail API, Large Language Models, and a distributed full-stack architecture to provide an intelligent productivity workflow through a unified dashboard.

---

# Architecture

```text
Frontend (Next.js / Vercel)
        │
        │ REST APIs + Session Cookies
        ▼
Backend (FastAPI / Render)
        │
        ├── Gmail API Integration
        ├── OAuth Authentication
        ├── LLM Processing Pipeline
        └── Encryption + Validation Layer
        ▼
PostgreSQL Database (Supabase)
```

---

# Core Features

* Google OAuth 2.0 authentication with secure session-based login
* Gmail inbox synchronization using the Gmail API
* Incremental email ingestion with duplicate prevention
* AI-powered extraction of:

  * email summaries
  * priorities
  * categories
  * actionable tasks
  * meetings and scheduling information
* Task tracking with status management
* Meeting dashboard and calendar-style organization
* One-click Sync & Process running as a background job with live progress
* Today view: overdue and due-today tasks, today's meetings, urgent emails
* Links from every task and meeting back to its email in Gmail
* "Add to Google Calendar" and .ics download for meetings
* Corrections: edit or dismiss tasks and meetings, change category and priority, re-analyse an email
* Email filters, paging and search
* Account deletion that revokes Gmail access and deletes all data
* User-scoped data isolation across all APIs
* Application-level encryption for sensitive user data
* Distributed deployment across independently hosted frontend/backend services

---

# Tech Stack

## Frontend

* Next.js
* React
* TypeScript
* Tailwind CSS
* Framer Motion

## Backend

* FastAPI
* PostgreSQL
* psycopg2
* Google OAuth 2.0
* Gmail API
* OpenRouter API
* Starlette Session Middleware

## AI / Processing

* Mistral LLM via OpenRouter
* Structured JSON extraction pipeline
* Schema validation and retry handling

## Deployment

* Frontend: Vercel
* Backend: Render
* Database: Supabase PostgreSQL

---

# System Design

The platform follows a distributed client-server architecture where the frontend communicates with a FastAPI backend through authenticated REST APIs.

The backend:

* manages Google OAuth authentication
* synchronizes Gmail data
* processes emails through an LLM pipeline
* validates extracted structured outputs
* stores processed productivity data in PostgreSQL

The frontend provides a productivity-focused dashboard for interacting with extracted tasks, meetings, and AI-generated summaries.

---

# AI Extraction Pipeline

The email processing pipeline converts unstructured email content into structured productivity entities.

### Processing Flow

1. Gmail emails are fetched through the Gmail API
2. Email metadata and content are normalized
3. Sensitive fields are encrypted before database storage
4. Unprocessed emails are passed to the LLM pipeline
5. The LLM generates structured JSON outputs
6. Backend validation ensures schema correctness
7. Tasks, meetings, summaries, and priorities are persisted to PostgreSQL

### Reliability Features

* JSON-mode requests plus strict validation of every field (dates, times, titles)
* Up to 3 attempts on timeouts, rate limits, server errors and malformed output
* Quoted reply history stripped and bodies capped before they reach the LLM
* Each email saved in its own transaction, so one failure never undoes the others
* Failing emails are retried at most 3 times, then skipped
* Duplicate email prevention and resumable incremental sync (oldest first, paged)

---

# Security Design

The system implements multiple security layers for authentication and sensitive data protection.

## Authentication

* Google OAuth 2.0 login
* Session-based authentication
* HttpOnly secure cookies
* SameSite cookie policies
* Cross-origin CORS configuration

## Data Protection

Application-level Fernet encryption is used for sensitive fields including:

* Gmail OAuth access tokens
* Gmail refresh tokens
* email sender fields
* email subjects
* raw email bodies
* AI summaries
* task and meeting titles and descriptions

Encrypted values are decrypted only when required for authenticated processing or Gmail API access.

---

# Database Design

The database follows a relational structure centered around user-owned email data.

## Core Relationships

```text
User
 └── Emails
      ├── Tasks
      └── Meetings
```

### Relationship Model

* One user → many emails
* One email → many tasks
* One email → many meetings

Tasks and meetings are always linked through their source email, ensuring strict user-level data isolation and traceability.

---

# Engineering Challenges Solved

* Secure cross-domain authentication between Vercel-hosted frontend and Render-hosted backend
* Reliable handling of inconsistent LLM outputs through validation and retry mechanisms
* Protection of sensitive OAuth credentials and email data using application-level encryption
* Incremental Gmail synchronization without duplicate ingestion
* Long-running sync and LLM work moved out of the request into polled background jobs

---

# API Overview

All state-changing requests need the `X-CSRF-Token` header (the token comes from `GET /me`).

| Method | Endpoint                     | Description                                          |
| ------ | ---------------------------- | ---------------------------------------------------- |
| GET    | `/login`                     | Start Google OAuth login                             |
| GET    | `/auth/callback`             | Handle OAuth callback (errors redirect to `/login?error=…`) |
| POST   | `/logout`                    | Sign out on every device                             |
| GET    | `/me`                        | Current user and CSRF token                          |
| DELETE | `/me`                        | Revoke Google access and delete all data             |
| POST   | `/jobs/sync-process`         | Start Sync & Process in the background               |
| GET    | `/jobs/{id}`, `/jobs/active` | Job status and progress                              |
| POST   | `/sync`                      | Sync Gmail messages (in the request)                 |
| POST   | `/process`                   | Analyse up to 50 unprocessed emails (in the request) |
| GET    | `/emails`                    | Emails, newest first; `category`, `priority`, `since`, `until`, paging |
| PATCH  | `/emails/{id}`               | Correct category or priority                         |
| POST   | `/emails/{id}/reprocess`     | Re-analyse one email, keeping user edits             |
| GET    | `/tasks`                     | Extracted tasks                                      |
| PATCH  | `/tasks/{id}`                | Edit a task                                          |
| PATCH  | `/tasks/{id}/status`         | Mark a task pending or completed                     |
| DELETE | `/tasks/{id}`                | Dismiss a task                                       |
| GET    | `/meetings`                  | Extracted meetings                                   |
| PATCH  | `/meetings/{id}`             | Edit a meeting                                       |
| DELETE | `/meetings/{id}`             | Dismiss a meeting                                    |

---

# Local Development

## Requirements

* Python 3.12, Node.js 22
* PostgreSQL (Docker is easiest)
* A Google OAuth web client with the Gmail read-only scope, and an OpenRouter API key

## Backend

```bash
docker run -d --name emailassist-pg -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres:16
python -m venv venv
venv/Scripts/pip install -r requirements-dev.txt   # venv/bin/pip on macOS/Linux
venv/Scripts/uvicorn run_api:app --reload --port 8000
```

Environment variables (a `.env` file in the project root works):

| Variable                  | Required | Notes |
| ------------------------- | -------- | ----- |
| `DATABASE_URL`            | yes      | e.g. `postgresql://postgres:postgres@localhost:5432/postgres` |
| `SECRET_KEY`              | yes      | Session signing key, 32+ random characters |
| `EMAIL_ENCRYPTION_KEY`    | yes      | Fernet key: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` |
| `OPENROUTER_API_KEY`      | yes      | |
| `LLM_MODEL`               | yes      | OpenRouter model id |
| `GOOGLE_CREDENTIALS`      | prod     | OAuth client JSON; locally `credentials_web.json` in the project root is used instead |
| `REDIRECT_URI`            | prod     | e.g. `http://localhost:8000/auth/callback` |
| `FRONTEND_URL`            | prod     | e.g. `http://localhost:3000` |
| `ENVIRONMENT`             | no       | `production` enables secure cross-site cookies |
| `LLM_JSON_MODE`           | no       | `json_object` (default), `json_schema` or `off` |
| `LLM_MAX_BODY_CHARS`      | no       | default 8000 |
| `LLM_TIMEOUT_SECONDS`     | no       | default 60 |
| `PROCESS_BATCH_SIZE`      | no       | emails per processing run, default 50 |
| `SESSION_MAX_AGE_SECONDS` | no       | idle timeout, default 7 days |
| `LOG_LEVEL`               | no       | default `INFO` |

Tables, columns and indexes are created or added at startup (`init_db`).

## Frontend

```bash
cd frontend
npm ci
NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

## Tests and checks

```bash
# backend: database tests need a Postgres database whose name contains "test"
docker exec emailassist-pg psql -U postgres -c "CREATE DATABASE emailassist_test"
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/emailassist_test venv/Scripts/pytest
venv/Scripts/ruff check .

# frontend
cd frontend && npm run lint && npx tsc --noEmit && npm test
```

CI runs all of these on every push (`.github/workflows/ci.yml`).

## Maintenance scripts

* `scripts/sync_all.py`: Sync & Process for every user; suitable for a cron job.
* `scripts/encrypt_existing_data.py [--dry-run]`: encrypt rows written before a field was encrypted. Safe to run repeatedly.

---
