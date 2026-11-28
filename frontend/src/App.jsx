import React, { useState } from "react";
import {
  Activity,
  BarChart3,
  CalendarClock,
  ClipboardCheck,
  FileUp,
  LogOut,
  Stethoscope
} from "lucide-react";
import { clearAuth, getStoredUser } from "./api";
import TopicChat from "./components/TopicChat";
import Dashboard from "./pages/Dashboard";
import GapReport from "./pages/GapReport";
import Login from "./pages/Login";
import Quiz from "./pages/Quiz";
import RevisionPlan from "./pages/RevisionPlan";
import Upload from "./pages/Upload";

export default function App() {
  const [user, setUser] = useState(getStoredUser());
  const [tab, setTab] = useState("upload");
  const [chatTopic, setChatTopic] = useState(null);

  if (!user) {
    return <Login onSuccess={(u) => setUser(u)} />;
  }

  function handleLogout() {
    clearAuth();
    setUser(null);
  }

  const navItems = [
    { id: "upload", label: "Materials & Map", icon: FileUp },
    { id: "quiz", label: "Diagnostic Quiz", icon: ClipboardCheck },
    { id: "gaps", label: "Gap Report", icon: Activity },
    { id: "plan", label: "Revision Plan", icon: CalendarClock },
    { id: "dashboard", label: "Progress Dashboard", icon: BarChart3 }
  ];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div>
          <div className="brand">
            <Stethoscope size={22} color="#60a5fa" />
            <span>GapFinder AI</span>
          </div>
          <nav className="nav-list">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  className={`nav-btn ${tab === item.id ? "active" : ""}`}
                  onClick={() => setTab(item.id)}
                >
                  <Icon size={17} />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        </div>

        <div className="sidebar-footer">
          <div style={{ color: "#f8fafc", fontWeight: 600 }}>{user.name}</div>
          <div style={{ marginBottom: "10px" }}>{user.email}</div>
          <button className="nav-btn" onClick={handleLogout} style={{ width: "100%", padding: "8px 10px" }}>
            <LogOut size={15} /> Sign Out
          </button>
        </div>
      </aside>

      <main className="main-area">
        {tab === "upload" && <Upload />}
        {tab === "quiz" && <Quiz onNavigateGapReport={() => setTab("gaps")} />}
        {tab === "gaps" && <GapReport onOpenChat={(topic) => setChatTopic(topic)} />}
        {tab === "plan" && <RevisionPlan />}
        {tab === "dashboard" && <Dashboard />}
      </main>

      {chatTopic && (
        <TopicChat topicName={chatTopic} onClose={() => setChatTopic(null)} />
      )}
    </div>
  );
}