import React, { useState } from "react";
import { Send, X } from "lucide-react";
import { apiRequest } from "../api";

export default function TopicChat({ topicName, onClose }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "ai",
      text: `Ask anything about "${topicName}". Answers are grounded strictly in your uploaded materials.`,
      citations: []
    }
  ]);

  async function handleSend(e) {
    e.preventDefault();
    if (!question.trim() || loading) return;

    const currentQ = question.trim();
    setMessages((prev) => [...prev, { role: "user", text: currentQ }]);
    setQuestion("");
    setLoading(true);

    try {
      const res = await apiRequest("/chat", {
        method: "POST",
        body: JSON.stringify({ topic_name: topicName, question: currentQ })
      });
      setMessages((prev) => [
        ...prev,
        { role: "ai", text: res.answer, citations: res.citations || [] }
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "ai", text: err.message, citations: [] }
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="chat-drawer">
      <div className="chat-header">
        <div>
          <strong>Explain This Topic</strong>
          <div className="subtitle" style={{ fontSize: "0.8rem" }}>
            {topicName}
          </div>
        </div>
        <button className="btn btn-secondary" onClick={onClose} style={{ padding: "6px 8px" }}>
          <X size={16} />
        </button>
      </div>

      <div className="chat-messages">
        {messages.map((msg, idx) => (
          <div key={idx} className={`chat-bubble ${msg.role}`}>
            <div style={{ whiteSpace: "pre-wrap" }}>{msg.text}</div>
            {msg.citations && msg.citations.length > 0 && (
              <div style={{ marginTop: "8px", display: "flex", flexWrap: "wrap", gap: "4px" }}>
                {msg.citations.map((c, i) => (
                  <span key={i} className="citation-tag">
                    {c}
                  </span>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <form className="chat-input-bar" onSubmit={handleSend}>
        <input
          className="input"
          placeholder="Ask from your study notes..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button className="btn" type="submit" disabled={loading}>
          <Send size={16} />
        </button>
      </form>
    </div>
  );
}