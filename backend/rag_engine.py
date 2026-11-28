import json
import os
import re
from dotenv import load_dotenv
from groq import Groq
from backend.ingestion import collection

load_dotenv()

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


def _get_groq_client() -> Groq:
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing in .env")
    return Groq(api_key=api_key)


def _parse_json_response(raw_text: str) -> dict:
    cleaned = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fenced:
        cleaned = fenced.group(1).strip()
    return json.loads(cleaned)


def retrieve_topic_context(
    user_id: int, query_text: str, doc_type: str = "notes", top_k: int = 4
) -> list[dict]:
    results = collection.query(
        query_texts=[query_text],
        n_results=top_k,
        where={"$and": [{"user_id": int(user_id)}, {"doc_type": doc_type}]},
    )

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    distances = (
        results.get("distances", [[]])[0]
        if results.get("distances")
        else [0.0] * len(docs)
    )

    retrieved_blocks = []
    for doc, meta, dist in zip(docs, metas, distances):
        section = meta.get("section_heading", "General Section")
        retrieved_blocks.append(
            {
                "content": doc,
                "filename": meta["filename"],
                "page": meta["page"],
                "section_heading": section,
                "citation": f"{meta['filename']}, Page {meta['page']} ({section})",
                "distance": round(float(dist), 4),
            }
        )
    return retrieved_blocks


def retrieve_all_chunks_by_type(user_id: int, doc_type: str) -> list[dict]:
    results = collection.get(
        where={"$and": [{"user_id": int(user_id)}, {"doc_type": doc_type}]}
    )
    docs = results.get("documents") or []
    metas = results.get("metadatas") or []

    blocks = []
    for doc, meta in zip(docs, metas):
        blocks.append(
            {
                "content": doc,
                "filename": meta["filename"],
                "page": meta["page"],
                "section_heading": meta.get("section_heading", "General Section"),
                "citation": f"{meta['filename']}, Page {meta['page']}",
            }
        )
    return blocks


def _call_groq_json(
    system_prompt: str, user_prompt: str, temperature: float = 0.2
) -> dict:
    client = _get_groq_client()
    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    content = completion.choices[0].message.content or "{}"
    return _parse_json_response(content)


def _call_groq_text(
    system_prompt: str, user_prompt: str, temperature: float = 0.2
) -> str:
    client = _get_groq_client()
    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return (completion.choices[0].message.content or "").strip()


def extract_syllabus_topics(syllabus_blocks: list[dict]) -> list[dict]:
    if not syllabus_blocks:
        return []

    context = "\n\n".join(
        [f"Source: {b['citation']}\n{b['content']}" for b in syllabus_blocks[:20]]
    )

    system_prompt = (
        "You extract structured course syllabi strictly from the provided text. "
        "Return valid JSON only."
    )
    user_prompt = f"""
Extract the main topics and their subtopics ONLY from the syllabus context below.
Return JSON with this exact schema:
{{
  "topics": [
    {{
      "name": "Topic Name",
      "subtopics": ["Subtopic 1", "Subtopic 2"]
    }}
  ]
}}

Syllabus Context:
{context}
"""
    data = _call_groq_json(system_prompt, user_prompt)
    return data.get("topics", [])


def extract_past_paper_questions(past_paper_blocks: list[dict]) -> list[str]:
    if not past_paper_blocks:
        return []

    context = "\n\n".join(
        [f"Source: {b['citation']}\n{b['content']}" for b in past_paper_blocks[:20]]
    )

    system_prompt = (
        "You extract individual exam questions from past question papers. "
        "Return valid JSON only."
    )
    user_prompt = f"""
Extract every distinct exam question from the past paper text below.
Return JSON with this exact schema:
{{
  "questions": ["Question 1 text", "Question 2 text"]
}}

Past Papers Context:
{context}
"""
    data = _call_groq_json(system_prompt, user_prompt)
    return data.get("questions", [])


def generate_grounded_quiz_questions(
    topic_name: str, retrieved_blocks: list[dict], count: int = 2
) -> list[dict]:
    if not retrieved_blocks:
        return []

    context = "\n\n".join(
        [f"Source: {b['citation']}\n{b['content']}" for b in retrieved_blocks]
    )

    system_prompt = (
        "You are a strict diagnostic exam generator. "
        "Use ONLY the provided context. Never use outside knowledge. "
        "Every question must cite the exact Source string from the context. Return valid JSON only."
    )
    user_prompt = f"""
Create {count} diagnostic questions on the topic "{topic_name}" using ONLY the context below.
Include a mix of "mcq" (4 options) and "short_answer" when count >= 2.

Return JSON with this exact schema:
{{
  "questions": [
    {{
      "question_type": "mcq",
      "question": "Question text grounded strictly in context",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "correct_answer": "Exact text of correct option or expected short answer",
      "citation": "Exact Source label from context",
      "source_excerpt": "Short 1-2 sentence quote from the context supporting the answer"
    }}
  ]
}}

Context:
{context}
"""
    data = _call_groq_json(system_prompt, user_prompt, temperature=0.3)
    return data.get("questions", [])


def evaluate_student_answer(
    question: str,
    question_type: str,
    correct_answer: str,
    student_answer: str,
    citation: str,
    source_excerpt: str,
) -> dict:
    if question_type == "mcq":
        is_exact = student_answer.strip().lower() == correct_answer.strip().lower()
        system_prompt = (
            "You are a diagnostic tutor grading an MCQ answer strictly using the source excerpt. "
            "Return valid JSON only."
        )
        user_prompt = f"""
Question: {question}
Correct Answer: {correct_answer}
Student Answer: {student_answer}
Is Correct: {is_exact}
Citation: {citation}
Source Excerpt: {source_excerpt}

Write a clear 2-sentence explanation of why the student's answer is right or wrong, citing "{citation}".
Return JSON:
{{
  "is_correct": {str(is_exact).lower()},
  "explanation": "Explanation with citation"
}}
"""
        data = _call_groq_json(system_prompt, user_prompt, temperature=0.1)
        return {
            "is_correct": bool(is_exact),
            "explanation": data.get(
                "explanation", f"Expected: {correct_answer} ({citation})."
            ),
        }

    system_prompt = (
        "You grade a short-answer response strictly against the provided reference answer and source excerpt. "
        "Return valid JSON only."
    )
    user_prompt = f"""
Question: {question}
Expected Answer: {correct_answer}
Student Answer: {student_answer}
Citation: {citation}
Source Excerpt: {source_excerpt}

Decide if the student's answer is conceptually correct based ONLY on the source excerpt.
Return JSON:
{{
  "is_correct": true or false,
  "explanation": "2-sentence explanation of what was right or missing, citing {citation}"
}}
"""
    data = _call_groq_json(system_prompt, user_prompt, temperature=0.1)
    return {
        "is_correct": bool(data.get("is_correct", False)),
        "explanation": data.get(
            "explanation", f"Reference answer: {correct_answer} ({citation})."
        ),
    }


def generate_topic_gap_reason(
    topic_name: str, correct: int, total: int, missed_items: list[dict]
) -> str:
    if total == 0:
        return f"Not yet tested on {topic_name}. Complete a diagnostic quiz to measure mastery."
    if not missed_items:
        return f"Answered {correct}/{total} correctly on {topic_name}, showing solid grasp of the source material."

    missed_summary = "\n".join(
        [
            f"- Q: {m['question']} | Student answered: {m['student_answer']} | Expected: {m['correct_answer']} ({m['citation']})"
            for m in missed_items[:5]
        ]
    )

    system_prompt = (
        "You diagnose student knowledge gaps concisely in one actionable sentence."
    )
    user_prompt = f"""
Topic: {topic_name}
Score: {correct}/{total}
Missed Questions:
{missed_summary}

Write ONE concise diagnostic sentence summarizing the exact concept gap.
"""
    return _call_groq_text(system_prompt, user_prompt, temperature=0.2)


def generate_adaptive_schedule(
    prioritized_topics: list[dict], days_available: int, hours_per_day: float
) -> dict:
    system_prompt = (
        "You build realistic, prioritized day-by-day revision schedules based on diagnostic gap data. "
        "Return valid JSON only."
    )
    user_prompt = f"""
Create a {days_available}-day revision plan with {hours_per_day} hours per day.
Prioritize Weak and high-priority_score topics first. Allocate minimal or quick-review time to Strong topics.

Prioritized Topics Data:
{json.dumps(prioritized_topics, indent=2)}

Return JSON with this exact schema:
{{
  "summary": "1-2 sentence strategy overview",
  "days": [
    {{
      "day": 1,
      "focus": "Main focus theme",
      "total_hours": {hours_per_day},
      "tasks": [
        {{
          "topic": "Topic Name",
          "status": "Weak",
          "hours": 1.0,
          "action": "Specific study action based on diagnostic gap"
        }}
      ]
    }}
  ]
}}
"""
    return _call_groq_json(system_prompt, user_prompt, temperature=0.2)


def answer_grounded_chat(
    topic_name: str, question: str, retrieved_blocks: list[dict]
) -> dict:
    if not retrieved_blocks:
        return {
            "answer": "Your uploaded study materials do not contain notes covering this topic yet. Upload relevant notes first.",
            "citations": [],
        }

    context = "\n\n".join(
        [f"Source: {b['citation']}\n{b['content']}" for b in retrieved_blocks]
    )

    system_prompt = (
        "You are a strictly grounded study tutor. "
        "Answer ONLY using the provided context. "
        "If the context does not contain the answer, explicitly say: "
        "'The uploaded study material does not cover this question.' "
        "Cite the exact Source label inline for every factual point."
    )
    user_prompt = f"""
Topic: {topic_name}
Student Question: {question}

Context:
{context}
"""
    answer = _call_groq_text(system_prompt, user_prompt, temperature=0.1)
    citations = list(dict.fromkeys([b["citation"] for b in retrieved_blocks]))
    return {"answer": answer, "citations": citations}