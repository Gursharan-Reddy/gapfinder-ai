from typing import List, Optional
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class QuizGenerateRequest(BaseModel):
    topic_ids: Optional[List[int]] = None
    questions_per_topic: int = Field(default=2, ge=1, le=5)


class SubmittedAnswerItem(BaseModel):
    topic_id: int
    topic_name: str
    question_type: str
    question: str
    options: Optional[List[str]] = None
    correct_answer: str
    student_answer: str
    citation: str
    source_excerpt: str


class QuizSubmitRequest(BaseModel):
    answers: List[SubmittedAnswerItem]


class RevisionPlanRequest(BaseModel):
    days_available: int = Field(default=5, ge=1, le=60)
    hours_per_day: float = Field(default=2.0, ge=0.5, le=12.0)


class ChatRequest(BaseModel):
    topic_name: str
    question: str