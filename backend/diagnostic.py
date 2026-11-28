import json
import chromadb
from sqlalchemy.orm import Session
from backend.database import QuizAnswer, QuizAttempt, RevisionPlan, Topic
from backend.rag_engine import (
    evaluate_student_answer,
    extract_past_paper_questions,
    extract_syllabus_topics,
    generate_adaptive_schedule,
    generate_grounded_quiz_questions,
    generate_topic_gap_reason,
    retrieve_all_chunks_by_type,
    retrieve_topic_context,
)


def classify_topic_gap(correct: int, total: int, exam_frequency: int) -> dict:
    accuracy = (correct / total) if total > 0 else 0.0

    if total == 0:
        status = "Weak" if exam_frequency > 0 else "Unattempted"
        color = "red" if exam_frequency > 0 else "gray"
    elif accuracy < 0.50:
        status = "Weak"
        color = "red"
    elif accuracy < 0.80:
        status = "Medium"
        color = "yellow"
    else:
        status = "Strong"
        color = "green"

    priority_score = round((1.0 - accuracy) * (1.0 + exam_frequency * 0.2), 2)

    return {
        "accuracy_pct": round(accuracy * 100, 1),
        "status": status,
        "badge_color": color,
        "priority_score": priority_score,
    }


def build_topic_map_and_weightage(db: Session, user_id: int) -> list[dict]:
    syllabus_blocks = retrieve_all_chunks_by_type(user_id, "syllabus")
    if not syllabus_blocks:
        syllabus_blocks = retrieve_all_chunks_by_type(user_id, "notes")
    if not syllabus_blocks:
        return []

    extracted_topics = extract_syllabus_topics(syllabus_blocks)
    if not extracted_topics:
        return []

    past_blocks = retrieve_all_chunks_by_type(user_id, "past_paper")
    past_questions = extract_past_paper_questions(past_blocks) if past_blocks else []

    topic_counts = {t["name"]: 0 for t in extracted_topics if t.get("name")}

    if past_questions and topic_counts:
        temp_client = chromadb.Client()
        col_name = f"topic_match_{user_id}"
        try:
            temp_client.delete_collection(col_name)
        except Exception:
            pass
        temp_col = temp_client.create_collection(name=col_name)

        topic_names = list(topic_counts.keys())
        topic_docs = [
            f"{t['name']}: {', '.join(t.get('subtopics', []))}"
            for t in extracted_topics
            if t.get("name")
        ]
        temp_col.add(
            ids=[f"t_{idx}" for idx in range(len(topic_names))],
            documents=topic_docs,
            metadatas=[{"topic_name": name} for name in topic_names],
        )

        for q in past_questions:
            match = temp_col.query(query_texts=[q], n_results=1)
            if match["metadatas"] and match["metadatas"][0]:
                matched_topic = match["metadatas"][0][0]["topic_name"]
                topic_counts[matched_topic] = topic_counts.get(matched_topic, 0) + 1

        try:
            temp_client.delete_collection(col_name)
        except Exception:
            pass

    db.query(Topic).filter(Topic.user_id == user_id).delete()
    db.commit()

    saved = []
    for item in extracted_topics:
        name = item.get("name", "").strip()
        if not name:
            continue
        subtopics = item.get("subtopics", [])
        freq = topic_counts.get(name, 0)
        row = Topic(
            user_id=user_id,
            name=name,
            subtopics_json=json.dumps(subtopics),
            past_paper_frequency=freq,
        )
        db.add(row)
        db.flush()
        saved.append(
            {
                "id": row.id,
                "name": row.name,
                "subtopics": subtopics,
                "past_paper_frequency": row.past_paper_frequency,
            }
        )

    db.commit()
    return saved


def build_diagnostic_quiz(
    db: Session, user_id: int, topic_ids: list[int] | None, questions_per_topic: int
) -> list[dict]:
    query = db.query(Topic).filter(Topic.user_id == user_id)
    if topic_ids:
        query = query.filter(Topic.id.in_(topic_ids))
    topics = query.all()

    quiz_questions = []
    for topic in topics:
        subtopics = json.loads(topic.subtopics_json or "[]")
        search_query = f"{topic.name} {' '.join(subtopics)}"
        retrieved = retrieve_topic_context(user_id, search_query, doc_type="notes", top_k=4)
        if not retrieved:
            retrieved = retrieve_topic_context(user_id, search_query, doc_type="syllabus", top_k=3)
        if not retrieved:
            continue

        generated = generate_grounded_quiz_questions(topic.name, retrieved, count=questions_per_topic)
        for q in generated:
            quiz_questions.append(
                {
                    "topic_id": topic.id,
                    "topic_name": topic.name,
                    "question_type": q.get("question_type", "mcq"),
                    "question": q.get("question", ""),
                    "options": q.get("options", []),
                    "correct_answer": q.get("correct_answer", ""),
                    "citation": q.get("citation", retrieved[0]["citation"]),
                    "source_excerpt": q.get("source_excerpt", retrieved[0]["content"][:220]),
                }
            )

    return quiz_questions


def grade_and_save_attempt(db: Session, user_id: int, submitted_answers: list) -> dict:
    previous_count = db.query(QuizAttempt).filter(QuizAttempt.user_id == user_id).count()
    attempt_num = previous_count + 1

    graded_results = []
    correct_count = 0

    for item in submitted_answers:
        eval_res = evaluate_student_answer(
            question=item.question,
            question_type=item.question_type,
            correct_answer=item.correct_answer,
            student_answer=item.student_answer,
            citation=item.citation,
            source_excerpt=item.source_excerpt,
        )
        is_correct = eval_res["is_correct"]
        if is_correct:
            correct_count += 1

        graded_results.append(
            {
                "topic_id": item.topic_id,
                "topic_name": item.topic_name,
                "question_type": item.question_type,
                "question": item.question,
                "student_answer": item.student_answer,
                "correct_answer": item.correct_answer,
                "is_correct": is_correct,
                "explanation": eval_res["explanation"],
                "citation": item.citation,
            }
        )

    total = len(graded_results)
    accuracy_pct = round((correct_count / total) * 100, 1) if total > 0 else 0.0

    attempt = QuizAttempt(
        user_id=user_id,
        attempt_number=attempt_num,
        total_questions=total,
        correct_answers=correct_count,
        accuracy_pct=accuracy_pct,
    )
    db.add(attempt)
    db.flush()

    for res in graded_results:
        db.add(
            QuizAnswer(
                attempt_id=attempt.id,
                user_id=user_id,
                topic_id=res["topic_id"],
                topic_name=res["topic_name"],
                question_type=res["question_type"],
                question=res["question"],
                student_answer=res["student_answer"],
                correct_answer=res["correct_answer"],
                is_correct=1 if res["is_correct"] else 0,
                explanation=res["explanation"],
                citation=res["citation"],
            )
        )

    db.commit()

    return {
        "attempt_id": attempt.id,
        "attempt_number": attempt_num,
        "total_questions": total,
        "correct_answers": correct_count,
        "accuracy_pct": accuracy_pct,
        "results": graded_results,
    }


def compute_gap_report(db: Session, user_id: int) -> list[dict]:
    topics = db.query(Topic).filter(Topic.user_id == user_id).all()
    all_answers = (
        db.query(QuizAnswer)
        .filter(QuizAnswer.user_id == user_id)
        .order_by(QuizAnswer.id.desc())
        .all()
    )

    latest_by_topic = {}
    for ans in all_answers:
        latest_by_topic.setdefault(ans.topic_id, []).append(ans)

    report = []
    for topic in topics:
        answers = latest_by_topic.get(topic.id, [])
        recent = answers[:6]
        total = len(recent)
        correct = sum(1 for a in recent if a.is_correct == 1)
        missed = [
            {
                "question": a.question,
                "student_answer": a.student_answer,
                "correct_answer": a.correct_answer,
                "citation": a.citation,
            }
            for a in recent
            if a.is_correct == 0
        ]

        classification = classify_topic_gap(correct, total, topic.past_paper_frequency)
        reason = generate_topic_gap_reason(topic.name, correct, total, missed)

        report.append(
            {
                "topic_id": topic.id,
                "topic_name": topic.name,
                "subtopics": json.loads(topic.subtopics_json or "[]"),
                "past_paper_frequency": topic.past_paper_frequency,
                "correct": correct,
                "total": total,
                "accuracy_pct": classification["accuracy_pct"],
                "status": classification["status"],
                "badge_color": classification["badge_color"],
                "priority_score": classification["priority_score"],
                "diagnostic_reason": reason,
            }
        )

    report.sort(key=lambda x: x["priority_score"], reverse=True)
    return report


def create_adaptive_revision_plan(
    db: Session, user_id: int, days_available: int, hours_per_day: float
) -> dict:
    gap_report = compute_gap_report(db, user_id)
    if not gap_report:
        return {"summary": "Upload syllabus and notes to generate a revision plan.", "days": []}

    plan_data = generate_adaptive_schedule(gap_report, days_available, hours_per_day)

    record = RevisionPlan(
        user_id=user_id,
        days_available=days_available,
        hours_per_day=hours_per_day,
        plan_json=json.dumps(plan_data),
    )
    db.add(record)
    db.commit()

    return {
        "id": record.id,
        "days_available": days_available,
        "hours_per_day": hours_per_day,
        "plan": plan_data,
        "created_at": record.created_at.isoformat(),
    }