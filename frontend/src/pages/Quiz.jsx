import React, { useEffect, useState } from "react";
import { CheckCircle2, Play, XCircle } from "lucide-react";
import { apiRequest } from "../api";

export default function Quiz({ onNavigateGapReport }) {
  const [topics, setTopics] = useState([]);
  const [selectedTopicIds, setSelectedTopicIds] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [graded, setGraded] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/topics")
      .then((res) => setTopics(res))
      .catch((err) => setError(err.message));
  }, []);

  function toggleTopic(id) {
    setSelectedTopicIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  }

  async function handleGenerate() {
    setError("");
    setGraded(null);
    setAnswers({});
    setLoading(true);
    try {
      const res = await apiRequest("/quiz/generate", {
        method: "POST",
        body: JSON.stringify({
          topic_ids: selectedTopicIds.length > 0 ? selectedTopicIds : null,
          questions_per_topic: 2
        })
      });
      setQuestions(res.questions);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function handleSubmit() {
    setError("");
    setLoading(true);
    try {
      const payload = questions.map((q, idx) => ({
        topic_id: q.topic_id,
        topic_name: q.topic_name,
        question_type: q.question_type,
        question: q.question,
        options: q.options || [],
        correct_answer: q.correct_answer,
        student_answer: answers[idx] || "",
        citation: q.citation,
        source_excerpt: q.source_excerpt
      }));

      const res = await apiRequest("/quiz/submit", {
        method: "POST",
        body: JSON.stringify({ answers: payload })
      });
      setGraded(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Diagnostic Quiz</h1>
          <p className="subtitle">
            Every question is generated strictly from retrieved passages with source citations.
          </p>
        </div>
        <button className="btn" onClick={handleGenerate} disabled={loading || topics.length === 0}>
          <Play size={16} /> {loading ? "Generating..." : "Start Diagnostic Quiz"}
        </button>
      </div>

      {error && <div className="error-box">{error}</div>}

      {topics.length > 0 && (
        <div className="card">
          <strong style={{ display: "block", marginBottom: "10px" }}>
            Filter Topics (leave unselected to test all topics)
          </strong>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
            {topics.map((t) => {
              const active = selectedTopicIds.includes(t.id);
              return (
                <button
                  key={t.id}
                  type="button"
                  className={`btn ${active ? "" : "btn-secondary"}`}
                  onClick={() => toggleTopic(t.id)}
                  style={{ padding: "7px 12px", fontSize: "0.85rem" }}
                >
                  {t.name}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {questions.length > 0 && !graded && (
        <div>
          {questions.map((q, idx) => (
            <div className="card" key={idx}>
              <div style={{ display: "flex", justifyContent: "space-between", gap: "10px", marginBottom: "8px" }}>
                <span className="badge badge-gray">{q.topic_name}</span>
                <span className="citation-tag">Source: {q.citation}</span>
              </div>
              <p style={{ fontWeight: 600, marginBottom: "12px" }}>
                {idx + 1}. {q.question}
              </p>

              {q.question_type === "mcq" && q.options?.length > 0 ? (
                <div>
                  {q.options.map((opt, oIdx) => (
                    <label
                      key={oIdx}
                      className={`option-item ${answers[idx] === opt ? "selected" : ""}`}
                    >
                      <input
                        type="radio"
                        name={`q_${idx}`}
                        checked={answers[idx] === opt}
                        onChange={() => setAnswers((prev) => ({ ...prev, [idx]: opt }))}
                      />
                      <span>{opt}</span>
                    </label>
                  ))}
                </div>
              ) : (
                <textarea
                  className="textarea"
                  rows={3}
                  placeholder="Write your short answer based on your study material..."
                  value={answers[idx] || ""}
                  onChange={(e) => setAnswers((prev) => ({ ...prev, [idx]: e.target.value }))}
                />
              )}
            </div>
          ))}

          <button className="btn" onClick={handleSubmit} disabled={loading}>
            {loading ? "Evaluating Answers..." : "Submit & Diagnose Gaps"}
          </button>
        </div>
      )}

      {graded && (
        <div>
          <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div>
              <h2>
                Attempt #{graded.attempt_number} Score: {graded.correct_answers}/{graded.total_questions} ({graded.accuracy_pct}%)
              </h2>
              <p className="subtitle">Your Gap Report and Revision Plan priorities have been updated.</p>
            </div>
            <button className="btn" onClick={onNavigateGapReport}>
              View Gap Report
            </button>
          </div>

          {graded.results.map((r, idx) => (
            <div className="card" key={idx}>
              <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "8px" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  {r.is_correct ? (
                    <CheckCircle2 size={20} color="#15803d" />
                  ) : (
                    <XCircle size={20} color="#b91c1c" />
                  )}
                  <strong>{r.topic_name}</strong>
                </div>
                <span className="citation-tag">{r.citation}</span>
              </div>
              <p style={{ fontWeight: 600, marginBottom: "8px" }}>{r.question}</p>
              <p style={{ fontSize: "0.9rem" }}>
                <strong>Your Answer:</strong> {r.student_answer || "(Blank)"}
              </p>
              <p style={{ fontSize: "0.9rem", marginBottom: "8px" }}>
                <strong>Expected Answer:</strong> {r.correct_answer}
              </p>
              <div
                style={{
                  background: "#f8fafc",
                  padding: "10px 12px",
                  borderRadius: "8px",
                  fontSize: "0.88rem"
                }}
              >
                {r.explanation}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}