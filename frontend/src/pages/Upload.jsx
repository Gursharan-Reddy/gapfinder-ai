import React, { useEffect, useState } from "react";
import { FileUp, Layers, Sparkles } from "lucide-react";
import { apiRequest } from "../api";

export default function Upload() {
  const [file, setFile] = useState(null);
  const [docType, setDocType] = useState("notes");
  const [documents, setDocuments] = useState([]);
  const [topics, setTopics] = useState([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function fetchAll() {
    try {
      const [docsRes, topicsRes] = await Promise.all([
        apiRequest("/documents"),
        apiRequest("/topics")
      ]);
      setDocuments(docsRes);
      setTopics(topicsRes);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    fetchAll();
  }, []);

  async function handleUpload(e) {
    e.preventDefault();
    if (!file) return;
    setError("");
    setMessage("");
    setBusy(true);

    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("doc_type", docType);
      const res = await apiRequest("/documents/upload", {
        method: "POST",
        body: formData
      });
      setMessage(`Uploaded ${res.filename} (${res.chunk_count} chunks indexed).`);
      setFile(null);
      await fetchAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleBuildTopics() {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await apiRequest("/topics/build", { method: "POST" });
      setTopics(res.topics);
      setMessage(`Extracted ${res.topics.length} syllabus topics and mapped past-paper weightage.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleLoadSample() {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      await apiRequest("/seed-sample", { method: "POST" });
      await fetchAll();
      setMessage("Loaded sample syllabus, notes, past paper, and built topic map.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Study Materials & Syllabus Map</h1>
          <p className="subtitle">
            Upload your syllabus, notes, and past exam papers to index chunks with citations.
          </p>
        </div>
        <button className="btn btn-outline" onClick={handleLoadSample} disabled={busy}>
          <Sparkles size={16} /> Load Demo Course Pack
        </button>
      </div>

      {error && <div className="error-box">{error}</div>}
      {message && <div className="success-box">{message}</div>}

      <div className="grid-2">
        <div className="card">
          <h3 style={{ marginBottom: "14px" }}>Upload Document (PDF / TXT)</h3>
          <form onSubmit={handleUpload}>
            <div className="form-group">
              <label>Document Category</label>
              <select
                className="select"
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
              >
                <option value="syllabus">Syllabus</option>
                <option value="notes">Study Material / Notes</option>
                <option value="past_paper">Past Exam Paper</option>
              </select>
            </div>
            <div className="form-group">
              <label>Select File</label>
              <input
                className="input"
                type="file"
                accept=".pdf,.txt"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                required
              />
            </div>
            <button className="btn" type="submit" disabled={busy || !file}>
              <FileUp size={16} /> {busy ? "Processing..." : "Upload & Index"}
            </button>
          </form>
        </div>

        <div className="card">
          <h3 style={{ marginBottom: "12px" }}>Indexed Files ({documents.length})</h3>
          {documents.length === 0 ? (
            <p className="subtitle">No files uploaded yet.</p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "10px" }}>
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: "10px 12px",
                    border: "1px solid #e2e8f0",
                    borderRadius: "8px"
                  }}
                >
                  <div>
                    <strong>{doc.filename}</strong>
                    <div className="subtitle" style={{ fontSize: "0.8rem" }}>
                      {doc.chunk_count} chunks stored in vector DB
                    </div>
                  </div>
                  <span className="badge badge-gray">{doc.doc_type}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div className="page-header" style={{ marginBottom: "14px" }}>
          <div>
            <h3>Syllabus Topic Map & Past-Paper Weightage</h3>
            <p className="subtitle">
              Topics extracted from syllabus and matched to past exam questions via vector search.
            </p>
          </div>
          <button className="btn" onClick={handleBuildTopics} disabled={busy}>
            <Layers size={16} /> Build Topic Map
          </button>
        </div>

        {topics.length === 0 ? (
          <p className="subtitle">Click "Build Topic Map" after uploading your files.</p>
        ) : (
          <div className="grid-3">
            {topics.map((t) => (
              <div
                key={t.id}
                style={{
                  border: "1px solid #e2e8f0",
                  borderRadius: "10px",
                  padding: "14px"
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: "8px" }}>
                  <strong>{t.name}</strong>
                  <span className="citation-tag">{t.past_paper_frequency} exam Qs</span>
                </div>
                <ul style={{ marginTop: "10px", paddingLeft: "18px", fontSize: "0.88rem", color: "#475569" }}>
                  {t.subtopics.map((s, idx) => (
                    <li key={idx}>{s}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}