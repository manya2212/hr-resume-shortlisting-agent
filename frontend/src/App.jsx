// App.jsx — Main React component for the HR Resume Shortlisting Agent
// 
// This single file contains the complete UI. It communicates with your
// FastAPI backend running on localhost:8000.
//
// The UI flows through 3 phases:
//   Phase 1 (Upload)     → User uploads JD + resumes
//   Phase 2 (Processing) → Pipeline runs; progress bar updates via polling
//   Phase 3 (Results)    → Ranked candidates table with score breakdown

import { useState, useEffect, useRef } from "react";

const API = "http://localhost:8000/api";

// ── Utility: Score → colour mapping ──────────────────────────────────────────
function scoreColor(score) {
  if (score >= 7.5) return "#22c55e";   // green
  if (score >= 5)   return "#f59e0b";   // amber
  return "#ef4444";                      // red
}

function recommendationStyle(rec) {
  if (!rec) return {};
  if (rec.includes("Hire") && !rec.includes("No"))
    return { background: "#dcfce7", color: "#166534", border: "1px solid #bbf7d0" };
  if (rec.includes("Maybe"))
    return { background: "#fef9c3", color: "#854d0e", border: "1px solid #fde68a" };
  return { background: "#fee2e2", color: "#991b1b", border: "1px solid #fecaca" };
}

// ── Sub-component: Score Bar ──────────────────────────────────────────────────
function ScoreBar({ score, max = 10 }) {
  const pct = (score / max) * 100;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      <div style={{
        flex: 1, height: 6, background: "#e5e7eb", borderRadius: 99, overflow: "hidden"
      }}>
        <div style={{
          width: `${pct}%`, height: "100%",
          background: scoreColor(score),
          borderRadius: 99,
          transition: "width 0.6s ease"
        }} />
      </div>
      <span style={{ fontSize: 13, fontWeight: 600, color: scoreColor(score), minWidth: 28 }}>
        {score}/10
      </span>
    </div>
  );
}

// ── Sub-component: Candidate Card ─────────────────────────────────────────────
function CandidateCard({ candidate, onOverride }) {
  const [expanded, setExpanded] = useState(false);
  const [showOverride, setShowOverride] = useState(false);
  const [overrideForm, setOverrideForm] = useState({
    dimension: "skills_match", new_score: "", reason: "", reviewer: "HR"
  });

  const dimensions = [
    { key: "skills_match",          label: "Skills Match",          weight: "30%" },
    { key: "experience_relevance",  label: "Experience Relevance",  weight: "25%" },
    { key: "education_certs",       label: "Education & Certs",     weight: "15%" },
    { key: "project_portfolio",     label: "Project / Portfolio",   weight: "20%" },
    { key: "communication_quality", label: "Communication Quality", weight: "10%" }
  ];

  function handleOverrideSubmit() {
    if (!overrideForm.new_score || !overrideForm.reason) return;
    onOverride(candidate.name, overrideForm);
    setShowOverride(false);
    setOverrideForm({ ...overrideForm, new_score: "", reason: "" });
  }

  return (
    <div style={{
      background: "#fff",
      border: "1px solid #e5e7eb",
      borderRadius: 12,
      marginBottom: 12,
      overflow: "hidden",
      boxShadow: "0 1px 3px rgba(0,0,0,0.06)",
      transition: "box-shadow 0.2s",
    }}>
      {/* Card Header */}
      <div
        onClick={() => setExpanded(!expanded)}
        style={{
          display: "flex", alignItems: "center", padding: "16px 20px",
          cursor: "pointer", gap: 16,
          background: expanded ? "#f8faff" : "#fff",
          borderBottom: expanded ? "1px solid #e5e7eb" : "none"
        }}
      >
        {/* Rank badge */}
        <div style={{
          width: 36, height: 36, borderRadius: "50%",
          background: candidate.rank <= 3 ? "#1d4ed8" : "#6b7280",
          color: "#fff", display: "flex", alignItems: "center",
          justifyContent: "center", fontWeight: 700, fontSize: 14, flexShrink: 0
        }}>
          #{candidate.rank}
        </div>

        {/* Name and recommendation */}
        <div style={{ flex: 1 }}>
          <div style={{ fontWeight: 600, fontSize: 15, color: "#111827", marginBottom: 2 }}>
            {candidate.name}
          </div>
          <span style={{
            ...recommendationStyle(candidate.recommendation),
            fontSize: 11, fontWeight: 600, padding: "2px 8px",
            borderRadius: 99, display: "inline-block"
          }}>
            {candidate.recommendation}
          </span>
          {candidate.hr_override && (
            <span style={{
              marginLeft: 6, fontSize: 11, padding: "2px 8px",
              background: "#eff6ff", color: "#1d4ed8",
              border: "1px solid #bfdbfe", borderRadius: 99
            }}>
               HR Override Applied
            </span>
          )}
        </div>

        {/* Total score */}
        <div style={{ textAlign: "right", flexShrink: 0 }}>
          <div style={{
            fontSize: 28, fontWeight: 800,
            color: scoreColor(candidate.weighted_total)
          }}>
            {candidate.weighted_total}
          </div>
          <div style={{ fontSize: 11, color: "#6b7280" }}>/ 10</div>
        </div>

        {/* Expand chevron */}
        <div style={{
          color: "#9ca3af", fontSize: 18, transition: "transform 0.2s",
          transform: expanded ? "rotate(180deg)" : "none"
        }}>▾</div>
      </div>

      {/* Expanded: dimension scores */}
      {expanded && (
        <div style={{ padding: "16px 20px" }}>
          <div style={{ marginBottom: 16 }}>
            {dimensions.map(({ key, label, weight }) => {
              const dim = candidate.dimension_scores[key];
              return (
                <div key={key} style={{ marginBottom: 14 }}>
                  <div style={{
                    display: "flex", justifyContent: "space-between",
                    marginBottom: 4, alignItems: "baseline"
                  }}>
                    <span style={{ fontSize: 13, fontWeight: 600, color: "#374151" }}>
                      {label}
                    </span>
                    <span style={{ fontSize: 11, color: "#9ca3af" }}>weight {weight}</span>
                  </div>
                  <ScoreBar score={dim.score} />
                  <div style={{
                    fontSize: 12, color: "#6b7280", marginTop: 4,
                    fontStyle: "italic", lineHeight: 1.4
                  }}>
                    {dim.justification}
                  </div>
                </div>
              );
            })}
          </div>

          {/* Override section */}
          {!showOverride ? (
            <button
              onClick={() => setShowOverride(true)}
              style={{
                fontSize: 12, padding: "6px 14px", border: "1px solid #d1d5db",
                borderRadius: 6, cursor: "pointer", background: "#fff",
                color: "#374151", fontWeight: 500
              }}
            >
               Override a Score
            </button>
          ) : (
            <div style={{
              background: "#f9fafb", border: "1px solid #e5e7eb",
              borderRadius: 8, padding: 16, marginTop: 8
            }}>
              <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 12, color: "#111827" }}>
                HR Score Override
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, marginBottom: 10 }}>
                <div>
                  <label style={{ fontSize: 12, color: "#6b7280", display: "block", marginBottom: 4 }}>
                    Dimension
                  </label>
                  <select
                    value={overrideForm.dimension}
                    onChange={e => setOverrideForm({ ...overrideForm, dimension: e.target.value })}
                    style={{
                      width: "100%", padding: "6px 8px", border: "1px solid #d1d5db",
                      borderRadius: 6, fontSize: 13, background: "#fff"
                    }}
                  >
                    {dimensions.map(d => (
                      <option key={d.key} value={d.key}>{d.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label style={{ fontSize: 12, color: "#6b7280", display: "block", marginBottom: 4 }}>
                    New Score (0–10)
                  </label>
                  <input
                    type="number" min="0" max="10" step="0.5"
                    placeholder="e.g. 8"
                    value={overrideForm.new_score}
                    onChange={e => setOverrideForm({ ...overrideForm, new_score: e.target.value })}
                    style={{
                      width: "100%", padding: "6px 8px", border: "1px solid #d1d5db",
                      borderRadius: 6, fontSize: 13, boxSizing: "border-box"
                    }}
                  />
                </div>
              </div>
              <div style={{ marginBottom: 10 }}>
                <label style={{ fontSize: 12, color: "#6b7280", display: "block", marginBottom: 4 }}>
                  Reviewer Name
                </label>
                <input
                  type="text" placeholder="e.g. Priya Sharma"
                  value={overrideForm.reviewer}
                  onChange={e => setOverrideForm({ ...overrideForm, reviewer: e.target.value })}
                  style={{
                    width: "100%", padding: "6px 8px", border: "1px solid #d1d5db",
                    borderRadius: 6, fontSize: 13, boxSizing: "border-box"
                  }}
                />
              </div>
              <div style={{ marginBottom: 12 }}>
                <label style={{ fontSize: 12, color: "#6b7280", display: "block", marginBottom: 4 }}>
                  Reason for Override
                </label>
                <textarea
                  rows={2} placeholder="e.g. Candidate has additional GitHub portfolio not captured in resume..."
                  value={overrideForm.reason}
                  onChange={e => setOverrideForm({ ...overrideForm, reason: e.target.value })}
                  style={{
                    width: "100%", padding: "6px 8px", border: "1px solid #d1d5db",
                    borderRadius: 6, fontSize: 13, resize: "vertical", boxSizing: "border-box"
                  }}
                />
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button
                  onClick={handleOverrideSubmit}
                  style={{
                    padding: "7px 16px", background: "#1d4ed8", color: "#fff",
                    border: "none", borderRadius: 6, cursor: "pointer",
                    fontWeight: 600, fontSize: 13
                  }}
                >
                  Apply Override
                </button>
                <button
                  onClick={() => setShowOverride(false)}
                  style={{
                    padding: "7px 16px", background: "#fff", color: "#6b7280",
                    border: "1px solid #d1d5db", borderRadius: 6, cursor: "pointer", fontSize: 13
                  }}
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Sub-component: Processing Screen ─────────────────────────────────────────
function ProcessingScreen({ status, scored, total, jdTitle }) {
  const steps = [
    { key: "parsing_jd",       label: "Parsing Job Description",    icon: "📄" },
    { key: "parsing_resumes",  label: "Extracting Candidate Profiles", icon: "👤" },
    { key: "scoring",          label: "Scoring Against Rubric",     icon: "⚖️" },
    { key: "ranking",          label: "Ranking & Generating Report", icon: "📊" },
  ];

  const currentIdx = steps.findIndex(s => s.key === status);

  return (
    <div style={{ maxWidth: 500, margin: "80px auto", textAlign: "center", padding: "0 20px" }}>
      <div style={{ fontSize: 48, marginBottom: 16 }}>🤖</div>
      <h2 style={{ fontSize: 22, fontWeight: 700, color: "#111827", marginBottom: 6 }}>
        Agent is Running
      </h2>
      {jdTitle && (
        <p style={{ color: "#6b7280", fontSize: 14, marginBottom: 32 }}>
          Screening for: <strong>{jdTitle}</strong>
        </p>
      )}

      <div style={{ textAlign: "left", marginBottom: 24 }}>
        {steps.map((step, idx) => {
          const isDone = idx < currentIdx;
          const isActive = idx === currentIdx;
          return (
            <div key={step.key} style={{
              display: "flex", alignItems: "center", gap: 12,
              padding: "10px 16px", borderRadius: 8, marginBottom: 6,
              background: isActive ? "#eff6ff" : isDone ? "#f0fdf4" : "#f9fafb",
              border: isActive ? "1px solid #bfdbfe" : isDone ? "1px solid #bbf7d0" : "1px solid #f3f4f6",
              transition: "all 0.3s"
            }}>
              <span style={{ fontSize: 20 }}>{step.icon}</span>
              <span style={{
                flex: 1, fontSize: 14, fontWeight: isActive ? 600 : 400,
                color: isActive ? "#1d4ed8" : isDone ? "#166534" : "#9ca3af"
              }}>
                {step.label}
              </span>
              <span style={{ fontSize: 16 }}>
                {isDone ? "✅" : isActive ? "⏳" : "○"}
              </span>
            </div>
          );
        })}
      </div>

      {/* Progress bar for scoring step */}
      {status === "scoring" && total > 0 && (
        <div style={{ marginTop: 8 }}>
          <div style={{
            display: "flex", justifyContent: "space-between",
            fontSize: 12, color: "#6b7280", marginBottom: 4
          }}>
            <span>Scoring candidates...</span>
            <span>{scored} / {total}</span>
          </div>
          <div style={{ height: 6, background: "#e5e7eb", borderRadius: 99 }}>
            <div style={{
              height: "100%", background: "#1d4ed8",
              width: `${(scored / total) * 100}%`,
              borderRadius: 99, transition: "width 0.4s ease"
            }} />
          </div>
        </div>
      )}
    </div>
  );
}

// ── Main App ──────────────────────────────────────────────────────────────────
export default function App() {
  const [phase, setPhase] = useState("upload"); // upload | processing | results
  const [sessionId, setSessionId] = useState(null);
  const [jdFile, setJdFile] = useState(null);
  const [resumeFiles, setResumeFiles] = useState([]);
  const [pipelineStatus, setPipelineStatus] = useState({});
  const [results, setResults] = useState([]);
  const [error, setError] = useState(null);
  const [uploadStatus, setUploadStatus] = useState({ jd: false, resumes: false });
  const pollRef = useRef(null);

  // Create a session on first load
  useEffect(() => {
    fetch(`${API}/session/new`, { method: "POST" })
      .then(r => r.json())
      .then(d => setSessionId(d.session_id))
      .catch(() => setError("Cannot connect to the API. Is FastAPI running on port 8000?"));
  }, []);

  // Upload JD automatically when user picks the file
  async function handleJdChange(e) {
    const file = e.target.files[0];
    if (!file) return;
    setJdFile(file);

    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API}/upload/jd/${sessionId}`, { method: "POST", body: form });
    if (res.ok) setUploadStatus(s => ({ ...s, jd: true }));
    else setError("Failed to upload JD. Check the file format (.txt or .pdf).");
  }

  // Upload resumes automatically when user picks files
  async function handleResumeChange(e) {
    const files = Array.from(e.target.files);
    if (!files.length) return;
    setResumeFiles(files);

    const form = new FormData();
    files.forEach(f => form.append("files", f));
    const res = await fetch(`${API}/upload/resumes/${sessionId}`, { method: "POST", body: form });
    if (res.ok) setUploadStatus(s => ({ ...s, resumes: true }));
    else setError("Failed to upload resumes.");
  }

  // Start the pipeline
  async function handleRun() {
    setError(null);
    const res = await fetch(`${API}/run-pipeline`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId })
    });
    if (!res.ok) {
      const d = await res.json();
      setError(d.detail);
      return;
    }
    setPhase("processing");
    startPolling();
  }

  // Poll /api/status every 2 seconds while the pipeline is running
  function startPolling() {
    pollRef.current = setInterval(async () => {
      const res = await fetch(`${API}/status/${sessionId}`);
      const data = await res.json();
      setPipelineStatus(data);

      if (data.status === "complete") {
        clearInterval(pollRef.current);
        setResults(data.results);
        setPhase("results");
      } else if (data.status === "error") {
        clearInterval(pollRef.current);
        setError(data.error || "Pipeline failed. Check the FastAPI terminal for details.");
        setPhase("upload");
      }
    }, 2000); // poll every 2 seconds
  }

  // Apply HR override
  async function handleOverride(candidateName, form) {
    const res = await fetch(`${API}/override`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: sessionId,
        candidate_name: candidateName,
        dimension: form.dimension,
        new_score: parseFloat(form.new_score),
        reason: form.reason,
        reviewer: form.reviewer
      })
    });
    if (res.ok) {
      const data = await res.json();
      setResults(data.results);
    } else {
      setError("Override failed. Check score is between 0 and 10.");
    }
  }

  // Start over with a new session
  async function handleReset() {
    clearInterval(pollRef.current);
    await fetch(`${API}/session/${sessionId}`, { method: "DELETE" });
    const res = await fetch(`${API}/session/new`, { method: "POST" });
    const d = await res.json();
    setSessionId(d.session_id);
    setPhase("upload");
    setJdFile(null);
    setResumeFiles([]);
    setResults([]);
    setError(null);
    setUploadStatus({ jd: false, resumes: false });
  }

  // ── Render ────────────────────────────────────────────────────────────────
  return (
    <div style={{
      minHeight: "100vh", background: "#f3f4f6",
      fontFamily: "'DM Sans', 'Segoe UI', sans-serif"
    }}>
      {/* Header */}
      <div style={{
        background: "#fff", borderBottom: "1px solid #e5e7eb",
        padding: "14px 24px", display: "flex", alignItems: "center",
        justifyContent: "space-between", position: "sticky", top: 0, zIndex: 100
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <span style={{ fontSize: 24 }}>🏢</span>
          <div>
            <div style={{ fontWeight: 700, fontSize: 16, color: "#111827" }}>
              HR Shortlisting Agent
            </div>
            <div style={{ fontSize: 11, color: "#9ca3af" }}>
              Powered by LangChain + GPT-4o
            </div>
          </div>
        </div>
        {sessionId && (
          <div style={{
            fontSize: 11, color: "#9ca3af", background: "#f9fafb",
            padding: "3px 10px", borderRadius: 99, border: "1px solid #e5e7eb"
          }}>
            Session: {sessionId}
          </div>
        )}
      </div>

      {/* Error Banner */}
      {error && (
        <div style={{
          background: "#fef2f2", border: "1px solid #fecaca",
          color: "#991b1b", padding: "10px 24px", fontSize: 13,
          display: "flex", justifyContent: "space-between", alignItems: "center"
        }}>
          <span> {error}</span>
          <button onClick={() => setError(null)} style={{
            background: "none", border: "none", cursor: "pointer",
            color: "#991b1b", fontSize: 16
          }}>×</button>
        </div>
      )}

      {/* ── Phase 1: Upload ── */}
      {phase === "upload" && (
        <div style={{ maxWidth: 640, margin: "48px auto", padding: "0 20px" }}>
          <h1 style={{ fontSize: 28, fontWeight: 800, color: "#111827", marginBottom: 6 }}>
            New Screening Run
          </h1>
          <p style={{ color: "#6b7280", fontSize: 14, marginBottom: 32 }}>
            Upload a job description and candidate resumes to get an AI-generated ranked shortlist.
          </p>

          {/* JD Upload */}
          <div style={{
            background: "#fff", border: "1px solid #e5e7eb",
            borderRadius: 12, padding: 24, marginBottom: 16,
            boxShadow: "0 1px 3px rgba(0,0,0,0.05)"
          }}>
            <div style={{
              display: "flex", justifyContent: "space-between",
              alignItems: "center", marginBottom: 12
            }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 15, color: "#111827" }}>
                  Job Description
                </div>
                <div style={{ fontSize: 12, color: "#9ca3af" }}>Upload a .txt or .pdf file</div>
              </div>
              {uploadStatus.jd && (
                <span style={{
                  background: "#dcfce7", color: "#166534",
                  padding: "3px 10px", borderRadius: 99, fontSize: 12, fontWeight: 600
                }}>
                  ✓ Uploaded
                </span>
              )}
            </div>
            <label style={{
              display: "block", border: "2px dashed",
              borderColor: uploadStatus.jd ? "#86efac" : "#d1d5db",
              borderRadius: 8, padding: 20, textAlign: "center",
              cursor: "pointer", background: uploadStatus.jd ? "#f0fdf4" : "#fafafa",
              transition: "all 0.2s"
            }}>
              <input
                type="file" accept=".txt,.pdf" onChange={handleJdChange}
                style={{ display: "none" }}
              />
              <div style={{ fontSize: 28, marginBottom: 6 }}>📄</div>
              <div style={{ fontSize: 13, color: "#6b7280" }}>
                {jdFile ? jdFile.name : "Click to select job description"}
              </div>
            </label>
          </div>

          {/* Resume Upload */}
          <div style={{
            background: "#fff", border: "1px solid #e5e7eb",
            borderRadius: 12, padding: 24, marginBottom: 24,
            boxShadow: "0 1px 3px rgba(0,0,0,0.05)"
          }}>
            <div style={{
              display: "flex", justifyContent: "space-between",
              alignItems: "center", marginBottom: 12
            }}>
              <div>
                <div style={{ fontWeight: 600, fontSize: 15, color: "#111827" }}>
                  Candidate Resumes
                </div>
                <div style={{ fontSize: 12, color: "#9ca3af" }}>
                  Upload multiple PDF or DOCX files at once
                </div>
              </div>
              {uploadStatus.resumes && (
                <span style={{
                  background: "#dcfce7", color: "#166534",
                  padding: "3px 10px", borderRadius: 99, fontSize: 12, fontWeight: 600
                }}>
                  ✓ {resumeFiles.length} uploaded
                </span>
              )}
            </div>
            <label style={{
              display: "block", border: "2px dashed",
              borderColor: uploadStatus.resumes ? "#86efac" : "#d1d5db",
              borderRadius: 8, padding: 20, textAlign: "center",
              cursor: "pointer", background: uploadStatus.resumes ? "#f0fdf4" : "#fafafa",
              transition: "all 0.2s"
            }}>
              <input
                type="file" accept=".pdf,.docx" multiple onChange={handleResumeChange}
                style={{ display: "none" }}
              />
              <div style={{ fontSize: 28, marginBottom: 6 }}>📂</div>
              <div style={{ fontSize: 13, color: "#6b7280" }}>
                {resumeFiles.length > 0
                  ? resumeFiles.map(f => f.name).join(", ")
                  : "Click to select resumes (hold Ctrl for multiple)"
                }
              </div>
            </label>
          </div>

          {/* Run button */}
          <button
            onClick={handleRun}
            disabled={!uploadStatus.jd || !uploadStatus.resumes}
            style={{
              width: "100%", padding: "14px",
              background: uploadStatus.jd && uploadStatus.resumes ? "#1d4ed8" : "#d1d5db",
              color: "#fff", border: "none", borderRadius: 10,
              fontSize: 16, fontWeight: 700, cursor: uploadStatus.jd && uploadStatus.resumes ? "pointer" : "not-allowed",
              transition: "background 0.2s"
            }}
          >
             Run Screening Pipeline
          </button>
          <p style={{ textAlign: "center", fontSize: 12, color: "#9ca3af", marginTop: 8 }}>
            Upload both files above to enable the pipeline
          </p>
        </div>
      )}

      {/* ── Phase 2: Processing ── */}
      {phase === "processing" && (
        <ProcessingScreen
          status={pipelineStatus.status}
          scored={pipelineStatus.scored}
          total={pipelineStatus.total}
          jdTitle={pipelineStatus.jd_title}
        />
      )}

      {/* ── Phase 3: Results ── */}
      {phase === "results" && (
        <div style={{ maxWidth: 800, margin: "40px auto", padding: "0 20px 40px" }}>
          {/* Results header */}
          <div style={{
            display: "flex", justifyContent: "space-between",
            alignItems: "center", marginBottom: 24
          }}>
            <div>
              <h1 style={{ fontSize: 24, fontWeight: 800, color: "#111827", marginBottom: 4 }}>
                Shortlist Results
              </h1>
              <p style={{ fontSize: 13, color: "#6b7280" }}>
                {results.length} candidates ranked · Click any card to see score breakdown
              </p>
            </div>
            <button
              onClick={handleReset}
              style={{
                padding: "8px 16px", border: "1px solid #d1d5db",
                borderRadius: 8, cursor: "pointer", background: "#fff",
                fontSize: 13, color: "#374151", fontWeight: 500
              }}
            >
              ↩ New Run
            </button>
          </div>

          {/* Summary bar */}
          <div style={{
            display: "grid", gridTemplateColumns: "repeat(3, 1fr)",
            gap: 12, marginBottom: 24
          }}>
            {[
              {
                label: "Hire", count: results.filter(r => r.recommendation?.includes("Hire") && !r.recommendation?.includes("No")).length,
                color: "#dcfce7", textColor: "#166534"
              },
              {
                label: "Maybe", count: results.filter(r => r.recommendation?.includes("Maybe")).length,
                color: "#fef9c3", textColor: "#854d0e"
              },
              {
                label: "No Hire", count: results.filter(r => r.recommendation?.includes("No")).length,
                color: "#fee2e2", textColor: "#991b1b"
              }
            ].map(({ label, count, color, textColor }) => (
              <div key={label} style={{
                background: color, borderRadius: 8,
                padding: "12px 16px", textAlign: "center"
              }}>
                <div style={{ fontSize: 24, fontWeight: 800, color: textColor }}>{count}</div>
                <div style={{ fontSize: 12, color: textColor, fontWeight: 600 }}>{label}</div>
              </div>
            ))}
          </div>

          {/* Candidate cards */}
          {results.map(candidate => (
            <CandidateCard
              key={candidate.name}
              candidate={candidate}
              onOverride={handleOverride}
            />
          ))}
        </div>
      )}
    </div>
  );
}