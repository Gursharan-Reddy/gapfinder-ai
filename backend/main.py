import base64
import hashlib
import hmac
import json
import os
import shutil
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from backend.database import (
    Document,
    QuizAnswer,
    QuizAttempt,
    RevisionPlan,
    Topic,
    User,
    get_db,
    init_db,
)
from backend.diagnostic import (
    build_diagnostic_quiz,
    build_topic_map_and_weightage,
    compute_gap_report,
    create_adaptive_revision_plan,
    grade_and_save_attempt,
)
from backend.ingestion import (
    delete_user_document_chunks,
    extract_chunks_with_metadata,
    store_chunks_in_vector_db,
)
from backend.models import (
    ChatRequest,
    LoginRequest,
    QuizGenerateRequest,
    QuizSubmitRequest,
    RegisterRequest,
    RevisionPlanRequest,
)
from backend.rag_engine import answer_grounded_chat, retrieve_topic_context
from backend.seed_demo import hash_password, seed_demo_user, seed_sample_materials

app = FastAPI(title="GapFinder AI - Diagnostic Study Assistant")

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    init_db()
    seed_demo_user()


def _create_token(user_id: int) -> str:
    secret = os.getenv("AUTH_SECRET", "gapfinder-salt").encode()
    payload = str(user_id).encode()
    sig = hmac.new(secret, payload, hashlib.sha256).hexdigest().encode()
    return base64.urlsafe_b64encode(payload + b"." + sig).decode()


def _verify_token(token: str) -> int:
    try:
        decoded = base64.urlsafe_b64decode(token.encode()).decode()
        uid_str, sig = decoded.split(".", 1)
        secret = os.getenv("AUTH_SECRET", "gapfinder-salt").encode()
        expected = hmac.new(secret, uid_str.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            raise ValueError("Invalid signature")
        return int(uid_str)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


def get_current_user(
    authorization: str = Header(default=""), db: Session = Depends(get_db)
) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    token = authorization.replace("Bearer ", "").strip()
    user_id = _verify_token(token)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


@app.post("/api/auth/register")
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == req.email.lower()).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        name=req.name.strip(),
        email=req.email.lower().strip(),
        password_hash=hash_password(req.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {
        "token": _create_token(user.id),
        "user": {"id": user.id, "name": user.name, "email": user.email},
    }


@app.post("/api/auth/login")
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email.lower().strip()).first()
    if not user or user.password_hash != hash_password(req.password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return {
        "token": _create_token(user.id),
        "user": {"id": user.id, "name": user.name, "email": user.email},
    }


@app.post("/api/seed-sample")
def load_sample_pack(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    docs = seed_sample_materials(db, user.id)
    topics = build_topic_map_and_weightage(db, user.id)
    return {"seeded_documents": docs, "topics": topics}


@app.post("/api/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    doc_type: str = Form(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if doc_type not in {"syllabus", "notes", "past_paper"}:
        raise HTTPException(
            status_code=400,
            detail="doc_type must be syllabus, notes, or past_paper",
        )

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in {".pdf", ".txt"}:
        raise HTTPException(
            status_code=400, detail="Only PDF and TXT files are supported"
        )

    safe_path = os.path.join("./storage/uploads", f"{user.id}_{file.filename}")
    with open(safe_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    delete_user_document_chunks(user.id, file.filename)
    chunks = extract_chunks_with_metadata(safe_path, file.filename, doc_type, user.id)
    count = store_chunks_in_vector_db(chunks)

    existing = (
        db.query(Document)
        .filter(Document.user_id == user.id, Document.filename == file.filename)
        .first()
    )
    if existing:
        existing.doc_type = doc_type
        existing.chunk_count = count
        doc = existing
    else:
        doc = Document(
            user_id=user.id,
            filename=file.filename,
            doc_type=doc_type,
            file_path=safe_path,
            chunk_count=count,
        )
        db.add(doc)

    db.commit()
    db.refresh(doc)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "doc_type": doc.doc_type,
        "chunk_count": doc.chunk_count,
    }


@app.get("/api/documents")
def list_documents(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    docs = (
        db.query(Document)
        .filter(Document.user_id == user.id)
        .order_by(Document.uploaded_at.desc())
        .all()
    )
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "doc_type": d.doc_type,
            "chunk_count": d.chunk_count,
            "uploaded_at": d.uploaded_at.isoformat(),
        }
        for d in docs
    ]


@app.post("/api/topics/build")
def build_topics(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    topics = build_topic_map_and_weightage(db, user.id)
    if not topics:
        raise HTTPException(
            status_code=400, detail="Upload a syllabus or study notes first."
        )
    return {"topics": topics}


@app.get("/api/topics")
def list_topics(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(Topic).filter(Topic.user_id == user.id).all()
    return [
        {
            "id": t.id,
            "name": t.name,
            "subtopics": json.loads(t.subtopics_json or "[]"),
            "past_paper_frequency": t.past_paper_frequency,
        }
        for t in rows
    ]


@app.post("/api/quiz/generate")
def generate_quiz(
    req: QuizGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    questions = build_diagnostic_quiz(
        db, user.id, req.topic_ids, req.questions_per_topic
    )
    if not questions:
        raise HTTPException(
            status_code=400,
            detail="Could not generate quiz. Ensure syllabus topics and study notes are uploaded.",
        )
    return {"questions": questions}


@app.post("/api/quiz/submit")
def submit_quiz(
    req: QuizSubmitRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not req.answers:
        raise HTTPException(status_code=400, detail="No answers submitted")
    return grade_and_save_attempt(db, user.id, req.answers)


@app.get("/api/gap-report")
def get_gap_report(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return {"report": compute_gap_report(db, user.id)}


@app.post("/api/revision-plan/generate")
def generate_revision_plan(
    req: RevisionPlanRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return create_adaptive_revision_plan(
        db, user.id, req.days_available, req.hours_per_day
    )


@app.get("/api/revision-plan/latest")
def get_latest_plan(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    latest = (
        db.query(RevisionPlan)
        .filter(RevisionPlan.user_id == user.id)
        .order_by(RevisionPlan.created_at.desc())
        .first()
    )
    if not latest:
        return {"plan": None}
    return {
        "id": latest.id,
        "days_available": latest.days_available,
        "hours_per_day": latest.hours_per_day,
        "plan": json.loads(latest.plan_json),
        "created_at": latest.created_at.isoformat(),
    }


@app.post("/api/chat")
def grounded_chat(req: ChatRequest, user: User = Depends(get_current_user)):
    query = f"{req.topic_name}: {req.question}"
    retrieved = retrieve_topic_context(user.id, query, doc_type="notes", top_k=4)
    if not retrieved:
        retrieved = retrieve_topic_context(
            user.id, query, doc_type="syllabus", top_k=3
        )
    return answer_grounded_chat(req.topic_name, req.question, retrieved)


@app.get("/api/dashboard/progress")
def get_progress(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user.id)
        .order_by(QuizAttempt.attempt_number.asc())
        .all()
    )

    attempt_history = [
        {
            "attempt": f"Attempt {a.attempt_number}",
            "attempt_number": a.attempt_number,
            "accuracy_pct": a.accuracy_pct,
            "correct": a.correct_answers,
            "total": a.total_questions,
            "date": a.created_at.strftime("%b %d, %H:%M"),
        }
        for a in attempts
    ]

    topic_answers = db.query(QuizAnswer).filter(QuizAnswer.user_id == user.id).all()
    topic_stats = {}
    for ans in topic_answers:
        entry = topic_stats.setdefault(ans.topic_name, {"correct": 0, "total": 0})
        entry["total"] += 1
        if ans.is_correct == 1:
            entry["correct"] += 1

    topic_breakdown = [
        {
            "topic": name,
            "accuracy_pct": round((vals["correct"] / vals["total"]) * 100, 1)
            if vals["total"] > 0
            else 0.0,
            "questions_answered": vals["total"],
        }
        for name, vals in topic_stats.items()
    ]

    return {
        "attempt_history": attempt_history,
        "topic_breakdown": topic_breakdown,
        "rag_architecture": {
            "stage_1_retrieval": "ChromaDB deterministic vector search filtered strictly by user_id and doc_type, returning top-k text chunks with filename, page, and section metadata.",
            "stage_2_generation": "Groq LLM receives ONLY the Stage 1 retrieved excerpts with strict context-only instructions and mandatory citation formatting.",
            "separation_guarantee": "Retrieval functions never invoke the LLM, and generation functions never query external knowledge or raw databases directly.",
        },
    }