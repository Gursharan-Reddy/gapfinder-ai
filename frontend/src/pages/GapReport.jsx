import React, { useEffect, useState } from "react";
import { MessageSquare, RefreshCw } from "lucide-react";
import { apiRequest } from "../api";

export default function GapReport({ onOpenChat }) {
  const [report, setReport] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function loadReport() {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest("/gap-report");
      setReport(res.report || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadReport();
  }, []);

  const weakCount = report.filter((r) => r.status === "Weak").length;
  const mediumCount = report.filter((r) => r.status === "Medium").length;
  const strongCount = report.filter((r) => r.status === "Strong").length;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Diagnostic Gap Report</h1>
          <p className="subtitle">
            Topics ranked by urgency using knowledge deficit and past-paper exam weightage.
          </p>
        </div>
        <button className="btn btn-secondary" onClick={loadReport} disabled={loading}>
          <RefreshCw size={16} /> Refresh Diagnosis
        </button>
      </div>

      {error && <div className="error-box">{error}</div>}

      <div className="grid-3" style={{ marginBottom: "18px" }}>
        <div className="card">
          <span className="badge badge-red">Weak (&lt;50%)</span>
          <h2 style={{ marginTop: "8px" }}>{weakCount} Topics</h2>
        </div>
        <div className="card">
          <span className="badge badge-yellow">Medium (50% - 79%)</span>
          <h2 style={{ marginTop: "8px" }}>{mediumCount} Topics</h2>
        </div>
        <div className="card">
          <span className="badge badge-green">Strong (80%+)</span>
          <h2 style={{ marginTop: "8px" }}>{strongCount} Topics</h2>
        </div>
      </div>

      {loading ? (
        <div className="card">Analyzing diagnostic results...</div>
      ) : report.length === 0 ? (
        <div className="card">Upload your syllabus and complete a quiz to see your Gap Report.</div>
      ) : (
        report.map((item) => (
          <div className="card" key={item.topic_id}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                  <h3>{item.topic_name}</h3>
                  <span className={`badge badge-${item.badge_color}`}>{item.status}</span>
                </div>
                <div className="subtitle" style={{ fontSize: "0.85rem" }}>
                  Accuracy: <strong>{item.accuracy_pct}%</strong> ({item.correct}/{item.total}) • Exam Weightage: <strong>{item.past_paper_frequency} past Qs</strong> • Priority Score: <strong>{item.priority_score}</strong>
                </div>
              </div>
              <button className="btn btn-outline" onClick={() => onOpenChat(item.topic_name)}>
                <MessageSquare size={15} /> Explain This Topic
              </button>
            </div>

            <div
              style={{
                marginTop: "12px",
                padding: "12px 14px",
                background: "#f8fafc",
                borderRadius: "8px",
                fontSize: "0.92rem"
              }}
            >
              <strong>Diagnosis:</strong> {item.diagnostic_reason}
            </div>
          </div>
        ))
      )}
    </div>
  );
}