import React, { useEffect, useState } from "react";
import { CalendarClock } from "lucide-react";
import { apiRequest } from "../api";

export default function RevisionPlan() {
  const [days, setDays] = useState(5);
  const [hours, setHours] = useState(2);
  const [planData, setPlanData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/revision-plan/latest")
      .then((res) => {
        if (res.plan) {
          setPlanData(res);
          setDays(res.days_available);
          setHours(res.hours_per_day);
        }
      })
      .catch(() => {});
  }, []);

  async function handleGenerate(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await apiRequest("/revision-plan/generate", {
        method: "POST",
        body: JSON.stringify({
          days_available: Number(days),
          hours_per_day: Number(hours)
        })
      });
      setPlanData(res);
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
          <h1>Adaptive Revision Plan</h1>
          <p className="subtitle">
            Prioritizes weak, high-weightage topics first. Retake quizzes and regenerate to shrink mastered topics.
          </p>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="card">
        <form onSubmit={handleGenerate} style={{ display: "flex", gap: "16px", alignItems: "flex-end", flexWrap: "wrap" }}>
          <div className="form-group" style={{ marginBottom: 0, width: "180px" }}>
            <label>Days Until Exam</label>
            <input
              className="input"
              type="number"
              min="1"
              max="60"
              value={days}
              onChange={(e) => setDays(e.target.value)}
            />
          </div>
          <div className="form-group" style={{ marginBottom: 0, width: "180px" }}>
            <label>Hours Per Day</label>
            <input
              className="input"
              type="number"
              step="0.5"
              min="0.5"
              max="12"
              value={hours}
              onChange={(e) => setHours(e.target.value)}
            />
          </div>
          <button className="btn" type="submit" disabled={loading}>
            <CalendarClock size={16} /> {loading ? "Building Schedule..." : "Generate / Update Plan"}
          </button>
        </form>
      </div>

      {planData?.plan && (
        <div>
          <div className="card">
            <h3>Strategy Summary</h3>
            <p className="subtitle" style={{ marginTop: "6px" }}>
              {planData.plan.summary}
            </p>
          </div>

          <div className="grid-2">
            {(planData.plan.days || []).map((d) => (
              <div className="card" key={d.day}>
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "10px" }}>
                  <h3>Day {d.day}: {d.focus}</h3>
                  <span className="citation-tag">{d.total_hours} hrs</span>
                </div>
                {(d.tasks || []).map((task, idx) => (
                  <div
                    key={idx}
                    style={{
                      padding: "10px 12px",
                      border: "1px solid #e2e8f0",
                      borderRadius: "8px",
                      marginBottom: "8px"
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "4px" }}>
                      <strong>{task.topic}</strong>
                      <span className="badge badge-gray">{task.hours}h • {task.status}</span>
                    </div>
                    <p style={{ fontSize: "0.88rem", color: "#475569" }}>{task.action}</p>
                  </div>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}