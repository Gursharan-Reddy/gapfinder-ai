<div align="center">

# GapFinder AI

### An AI-Powered Diagnostic Study Assistant

*Upload your syllabus, notes, and past papers. Find your knowledge gaps. Get a revision plan that adapts as you improve.*

[![Live Demo](https://img.shields.io/badge/Live%20Demo-Vercel-000000?style=for-the-badge&logo=vercel)](https://frontend-fdob.vercel.app/)
[![API Docs](https://img.shields.io/badge/API%20Docs-Swagger-85EA2D?style=for-the-badge&logo=swagger&logoColor=black)](https://gapfinder-ai-ijbj.onrender.com/docs)

![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector%20Store-FF6F00)
![Groq](https://img.shields.io/badge/Groq-LLM-F55036)

</div>

---

## Table of Contents

- [Overview](#overview)
- [Live Demo](#live-demo)
- [Core Diagnostic Loop](#core-diagnostic-loop)
- [Key Features](#key-features)
- [RAG Architecture](#rag-architecture)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [API Reference](#api-reference)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [Author](#author)

---

## Overview

GapFinder AI is a full-stack Retrieval-Augmented Generation (RAG) study application designed to work like a **study doctor**. Rather than waiting for students to ask questions, it:

1. Ingests the student's own **syllabus, study notes, and past exam papers**.
2. Generates **grounded diagnostic quizzes** with exact source citations.
3. Identifies **topic-level knowledge gaps**.
4. Builds an **adaptive, time-bound revision plan** that updates as the student improves.

Every question, explanation, and tutor answer is generated exclusively from the student's own course files, which eliminates hallucinated content.

---

## Live Demo

| Resource | Link / Details |
| :--- | :--- |
| **Web App (Frontend)** | [frontend-fdob.vercel.app](https://frontend-fdob.vercel.app/) |
| **Backend API (Render)** | [gapfinder-ai-ijbj.onrender.com](https://gapfinder-ai-ijbj.onrender.com) |
| **API Docs (Swagger UI)** | [gapfinder-ai-ijbj.onrender.com/docs](https://gapfinder-ai-ijbj.onrender.com/docs) |
| **Demo Email** | `student@demo.com` |
| **Demo Password** | `demo123` |

> [!NOTE]
> **For reviewers:** The backend runs on Render's free tier, which spins down after 15 minutes of inactivity. The first login or API request after idle time may take **30-50 seconds** to wake the server.
>
> Once logged in, click **Load Demo Course Pack** on the **Materials & Map** page to test the full diagnostic loop with a pre-packaged syllabus, notes, and past paper.

---

## Core Diagnostic Loop

```text
Upload Materials (Syllabus, Notes, Past Papers)
        │
        ▼
Build Syllabus Topic Map + Past-Paper Exam Weightage
        │
        ▼
Take Grounded Diagnostic Quiz (MCQs & Short Answer with Citations)
        │
        ▼
Inspect Gap Report (Weak / Medium / Strong + Diagnostic Reasons)
        │
        ├──► Ask "Explain This Topic" (Strictly Grounded RAG Tutor)
        │
        ▼
Generate Adaptive Revision Plan (Prioritized by Deficit × Weightage)
        │
        ▼
Re-test & Track Attempt-Over-Attempt Growth on Progress Dashboard
```

---

## Key Features

### Authentication and Persistence
PBKDF2-SHA256 password hashing with HMAC-signed bearer tokens and pre-seeded demo credentials. SQLite stores documents, topic maps, quiz attempts, and revision plans.

### Document Ingestion and Metadata Chunking
- Supports `.pdf` (via PyMuPDF) and `.txt` uploads.
- Documents are categorized as **Syllabus**, **Study Material / Notes**, or **Past Exam Paper**.
- Text is split into overlapping **650-character chunks**, each tagged with `user_id`, `filename`, `doc_type`, `page`, and `section_heading`.

### Syllabus Topic Map and Past-Paper Weightage
Extracts a structured hierarchy of topics and subtopics from syllabi, pulls individual questions from past papers, and uses vector similarity search to match each question to a syllabus topic. This quantifies how often each topic appears in exams.

### Grounded Diagnostic Quiz and Evaluator
- Generates topic-specific MCQs and short-answer questions strictly from retrieved notes.
- Every question shows a source citation badge: `filename, Page X (Section)`.
- Submissions return cited explanations for why each answer is right or wrong.

### Diagnostic Gap Report
The primary output. It aggregates quiz accuracy per topic, classifies mastery into color-coded tiers, and synthesizes a concise diagnosis of the missed concepts.

| Tier | Accuracy | Indicator |
| :--- | :---: | :---: |
| **Weak** | `< 50%` (or unattempted high-weightage topics) | 🔴 Red |
| **Medium** | `50% - 79%` | 🟡 Yellow |
| **Strong** | `>= 80%` | 🟢 Green |

### Adaptive Revision Plan
Takes an exam countdown (`days_available`) and a daily study budget (`hours_per_day`), ranks topics with a weighted urgency formula, and generates a day-by-day schedule. Mastered topics shrink automatically after later quiz attempts.

### Grounded "Explain This Topic" Tutor
A slide-out assistant restricted to the student's uploaded material, with inline citations. If a question falls outside the uploaded files, it says so explicitly rather than guessing.

### Progress Dashboard
Interactive Recharts visualizations of attempt-over-attempt accuracy trends and per-topic performance, plus an architectural summary of the RAG pipeline.

---

## RAG Architecture

GapFinder AI enforces a strict two-stage pipeline in `backend/rag_engine.py`, separating **retrieval** from **generation**:

```text
Student Request (Topic / Question)
        │
        ▼
┌──────────────────────────────────────────────────────────┐
│ STAGE 1: DETERMINISTIC RETRIEVAL (ChromaDB Only)         │
│ • Functions: retrieve_topic_context()                    │
│              retrieve_all_chunks_by_type()               │
│ • Filters strictly by user_id AND doc_type               │
│ • Returns top-k chunks + filename, page, section_heading │
│ • Zero LLM calls occur in this stage                     │
└───────────────────────────┬──────────────────────────────┘
                            │ Verified Context + Citations
                            ▼
┌──────────────────────────────────────────────────────────┐
│ STAGE 2: CONSTRAINED GENERATION (Groq LLM Only)          │
│ • Functions: generate_grounded_quiz_questions()          │
│              evaluate_student_answer()                   │
│              answer_grounded_chat()                      │
│ • Receives ONLY Stage 1 output                           │
│ • Instructed to refuse outside knowledge & cite sources  │
│ • Never queries vector store or external web directly    │
└──────────────────────────────────────────────────────────┘
```

### Stage Usage by Feature

| Feature | Stage 1 (Retrieval) | Stage 2 (Generation) |
| :--- | :--- | :--- |
| **Topic Map & Weightage** | Fetches all `syllabus` and `past_paper` chunks; vector-matches past questions to topics | Extracts a structured JSON topic tree and distinct past-paper questions |
| **Diagnostic Quiz** | Retrieves top 4 `notes` chunks per topic with page/section metadata | Generates grounded MCQs and short-answer questions with exact citation strings |
| **Answer Evaluation** | Supplies the exact source excerpt attached to the question | Grades the response against the excerpt and explains why it is right or wrong |
| **Gap Report** | Aggregates stored quiz answers and past-paper frequency from SQLite | Synthesizes a one-sentence concept-gap diagnosis from missed questions |
| **Revision Plan** | Computes priority score deterministically per topic | Formats prioritized topics into a realistic day-by-day schedule |
| **Topic Tutor Chat** | Queries ChromaDB for the top 4 relevant `notes` chunks | Answers strictly from retrieved context with inline citations |

### Priority Scoring Formula

Revision urgency is computed deterministically in `backend/diagnostic.py`:

$$\text{Priority Score} = (1 - \text{Accuracy}) \times (1 + 0.2 \times \text{Past Paper Frequency})$$

Weak topics that appear frequently in past exams receive the highest score and are scheduled first.

---

## Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | React 18, Vite, Vanilla CSS, Recharts, Lucide React | SPA interface, quiz runner, gap report, charts, chat drawer |
| **Backend API** | FastAPI, Uvicorn, Pydantic | REST API, file uploads, auth middleware, JSON validation |
| **Relational DB** | SQLite, SQLAlchemy ORM | Users, documents, topics, quiz attempts, answers, plans |
| **Vector Store** | ChromaDB (PersistentClient) | Local embeddings and metadata-filtered semantic search |
| **LLM Provider** | Groq API (`openai/gpt-oss-120b`) | Fast structured JSON and grounded text generation |
| **Document Parsing** | PyMuPDF (`fitz`) | Page-level PDF text extraction with heading detection |
| **Deployment** | Render (backend) + Vercel (frontend) | Cloud hosting with environment-based CORS and API routing |

---

## Project Structure

```text
gapfinder-ai/
├── backend/
│   ├── __init__.py
│   ├── main.py              # FastAPI app, CORS, auth middleware, REST endpoints
│   ├── database.py          # SQLAlchemy models and SQLite session setup
│   ├── models.py            # Pydantic request schemas
│   ├── ingestion.py         # PDF/TXT extraction, overlapping chunking, ChromaDB indexing
│   ├── rag_engine.py        # Stage 1 Retrieval and Stage 2 Groq Generation
│   ├── diagnostic.py        # Topic mapping, quiz builder, grading, gap scoring, plan builder
│   └── seed_demo.py         # Demo user seeding and sample course material generator
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js       # Dev proxy forwarding /api to localhost:8000
│   └── src/
│       ├── main.jsx
│       ├── api.js           # Fetch wrapper with Bearer token & VITE_API_URL support
│       ├── App.jsx          # Navigation shell and chat drawer state
│       ├── App.css          # Responsive styling and status badge design system
│       ├── components/
│       │   └── TopicChat.jsx    # Grounded "Explain This Topic" sidebar
│       └── pages/
│           ├── Login.jsx        # Sign-in / registration with demo credentials
│           ├── Upload.jsx       # Document uploader, indexed list, topic map
│           ├── Quiz.jsx         # Diagnostic quiz runner and cited grading view
│           ├── GapReport.jsx    # Color-coded Weak/Medium/Strong diagnosis
│           ├── RevisionPlan.jsx # Adaptive time-bound study schedule generator
│           └── Dashboard.jsx    # Attempt & topic charts + RAG architecture panel
├── storage/                 # Auto-created at runtime (uploads, chroma_db, study_app.db)
├── Procfile                 # Process definition for cloud deployment
├── requirements.txt         # Python dependencies
└── .env                     # Local environment variables (excluded from Git)
```

---

## API Reference

Interactive documentation is available at [`/docs`](https://gapfinder-ai-ijbj.onrender.com/docs) (Swagger UI).

| Method | Endpoint | Auth | Description |
| :--- | :--- | :---: | :--- |
| `POST` | `/api/auth/register` | No | Create a student account and return a bearer token |
| `POST` | `/api/auth/login` | No | Authenticate a user and return a bearer token |
| `POST` | `/api/seed-sample` | Yes | Load the built-in sample syllabus, notes, and past paper, and build the topic map |
| `POST` | `/api/documents/upload` | Yes | Upload a PDF/TXT file (`syllabus`, `notes`, or `past_paper`) and index its chunks |
| `GET` | `/api/documents` | Yes | List the current user's documents and chunk counts |
| `POST` | `/api/topics/build` | Yes | Extract syllabus topics and compute past-paper frequency weightage |
| `GET` | `/api/topics` | Yes | Retrieve the user's syllabus topic map |
| `POST` | `/api/quiz/generate` | Yes | Generate grounded MCQ and short-answer questions with citations |
| `POST` | `/api/quiz/submit` | Yes | Evaluate answers, save the attempt, and return cited explanations |
| `GET` | `/api/gap-report` | Yes | Compute Weak/Medium/Strong classifications, priority scores, and diagnoses |
| `POST` | `/api/revision-plan/generate` | Yes | Build and save an adaptive day-by-day revision schedule |
| `GET` | `/api/revision-plan/latest` | Yes | Fetch the most recently generated revision plan |
| `POST` | `/api/chat` | Yes | Ask a strictly grounded question on a topic using uploaded notes |
| `GET` | `/api/dashboard/progress` | Yes | Return accuracy history, topic breakdown, and RAG pipeline info |

---

## Getting Started

### Prerequisites

- **Python 3.11+** (3.11 recommended for prebuilt binary wheels)
- **Node.js 18+**
- A **Groq API key** from [console.groq.com](https://console.groq.com)

### 1. Clone the Repository

```bash
git clone https://github.com/Gursharan-Reddy/gapfinder-ai.git
cd gapfinder-ai
```

### 2. Configure Environment Variables

Create a `.env` file in the project root:

```env
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
AUTH_SECRET=replace_with_a_64_char_random_hex_string
ALLOWED_ORIGINS=*
```

Generate a secure `AUTH_SECRET`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### 3. Start the Backend (Terminal 1)

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

**macOS / Linux:**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

### 4. Start the Frontend (Terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) and sign in with `student@demo.com` / `demo123`.

---

## Environment Variables

| Variable | Service | Required | Description |
| :--- | :--- | :---: | :--- |
| `GROQ_API_KEY` | Backend (Render / Local) | Yes | API key for Groq LLM completions |
| `GROQ_MODEL` | Backend (Render / Local) | No | Defaults to `openai/gpt-oss-120b` |
| `AUTH_SECRET` | Backend (Render / Local) | Yes | Secret for password hashing and HMAC token signing |
| `ALLOWED_ORIGINS` | Backend (Render / Local) | No | Comma-separated allowed CORS origins (defaults to `*`) |
| `PYTHON_VERSION` | Backend (Render) | Recommended | Set to `3.11.11` to use prebuilt wheels for `pydantic-core` and `chromadb` |
| `VITE_API_URL` | Frontend (Vercel) | Yes (prod) | Deployed backend base URL, e.g. `https://gapfinder-ai-ijbj.onrender.com` |

---

## Author

**B Gursharan Reddy**
GitHub: [@Gursharan-Reddy](https://github.com/Gursharan-Reddy)
