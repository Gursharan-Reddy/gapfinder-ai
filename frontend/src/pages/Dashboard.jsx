import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis
} from "recharts";
import { apiRequest } from "../api";

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest("/dashboard/progress")
      .then((res) => setData(res))
      .catch((err) => setError(err.message));
  }, []);

  if (error) return <div className="error-box">{error}</div>;
  if (!data) return <div className="card">Loading progress dashboard...</div>;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Progress Dashboard</h1>
          <p className="subtitle">
            Track score improvements across attempts and verify RAG architecture separation.
          </p>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginBottom: "14px" }}>Attempt-Over-Attempt Accuracy (%)</h3>
          {data.attempt_history.length === 0 ? (
            <p className="subtitle">Complete your first diagnostic quiz to track progress.</p>
          ) : (
            <div style={{ width: "100%", height: 260 }}>
              <ResponsiveContainer>
                <LineChart data={data.attempt_history}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="attempt" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Line type="monotone" dataKey="accuracy_pct" stroke="#2563eb" strokeWidth={3} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card">
          <h3 style={{ marginBottom: "14px" }}>Accuracy by Topic (%)</h3>
          {data.topic_breakdown.length === 0 ? (
            <p className="subtitle">No topic attempts recorded yet.</p>
          ) : (
            <div style={{ width: "100%", height: 260 }}>
              <ResponsiveContainer>
                <BarChart data={data.topic_breakdown}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="topic" />
                  <YAxis domain={[0, 100]} />
                  <Tooltip />
                  <Bar dataKey="accuracy_pct" fill="#2563eb" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <h3 style={{ marginBottom: "12px" }}>RAG Architecture: Retrieval vs Generation Separation</h3>
        <div className="grid-3">
          <div style={{ padding: "12px", background: "#f8fafc", borderRadius: "8px" }}>
            <strong>Stage 1: Deterministic Retrieval</strong>
            <p className="subtitle" style={{ marginTop: "6px" }}>
              {data.rag_architecture.stage_1_retrieval}
            </p>
          </div>
          <div style={{ padding: "12px", background: "#f8fafc", borderRadius: "8px" }}>
            <strong>Stage 2: Constrained Generation</strong>
            <p className="subtitle" style={{ marginTop: "6px" }}>
              {data.rag_architecture.stage_2_generation}
            </p>
          </div>
          <div style={{ padding: "12px", background: "#f8fafc", borderRadius: "8px" }}>
            <strong>Hallucination Guardrail</strong>
            <p className="subtitle" style={{ marginTop: "6px" }}>
              {data.rag_architecture.separation_guarantee}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}