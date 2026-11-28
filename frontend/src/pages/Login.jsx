import React, { useState } from "react";
import { Stethoscope } from "lucide-react";
import { apiRequest, setAuth } from "../api";

export default function Login({ onSuccess }) {
  const [isRegister, setIsRegister] = useState(false);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("student@demo.com");
  const [password, setPassword] = useState("demo123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const endpoint = isRegister ? "/auth/register" : "/auth/login";
      const payload = isRegister ? { name, email, password } : { email, password };
      const data = await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify(payload)
      });
      setAuth(data.token, data.user);
      onSuccess(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-wrapper">
      <div className="card login-card">
        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "8px" }}>
          <Stethoscope size={26} color="#2563eb" />
          <h2>GapFinder AI</h2>
        </div>
        <p className="subtitle" style={{ marginBottom: "20px" }}>
          Diagnostic study assistant powered by grounded RAG.
        </p>

        {error && <div className="error-box">{error}</div>}

        <form onSubmit={handleSubmit}>
          {isRegister && (
            <div className="form-group">
              <label>Full Name</label>
              <input
                className="input"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
          )}

          <div className="form-group">
            <label>Email</label>
            <input
              className="input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="form-group">
            <label>Password</label>
            <input
              className="input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <button className="btn" style={{ width: "100%", justifyContent: "center" }} disabled={loading}>
            {loading ? "Please wait..." : isRegister ? "Create Account" : "Sign In"}
          </button>
        </form>

        <div style={{ marginTop: "14px", fontSize: "0.85rem", color: "#5a647a" }}>
          Demo credentials: <strong>student@demo.com</strong> / <strong>demo123</strong>
        </div>

        <button
          className="btn btn-secondary"
          style={{ width: "100%", justifyContent: "center", marginTop: "12px" }}
          onClick={() => setIsRegister(!isRegister)}
        >
          {isRegister ? "Already have an account? Sign In" : "Need an account? Register"}
        </button>
      </div>
    </div>
  );
}