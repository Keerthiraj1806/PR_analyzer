"use client";

import { useEffect, useState } from "react";

interface PullRequestLog {
  number: string;
  title: string;
  author: string;
  timestamp: string;
  verdict: string;
}

interface AgentState {
  soul: string;
  rules: string;
  repositories: Record<string, PullRequestLog[]>;
}

export default function AgentDashboard() {
  const [state, setState] = useState<AgentState>({ soul: "Connecting...", rules: "Connecting...", repositories: {} });
  const [selectedRepo, setSelectedRepo] = useState<string>("");
  const [selectedPR, setSelectedPR] = useState<PullRequestLog | null>(null);
  const [isHealthy, setIsHealthy] = useState(false);
  const [showPolicyModal, setShowPolicyModal] = useState(false);

  useEffect(() => {
    // ⚡ Establishes the real-time Server-Sent Events stream connection
    const eventSource = new EventSource("http://localhost:8000/agent/stream");

    eventSource.addEventListener("update", (event) => {
      try {
        const data = JSON.parse(event.data);
        const repos = data.repositories || {};

        setIsHealthy(true);
        setState({
          soul: data.soul || "",
          rules: data.rules || "",
          repositories: repos,
        });

        // Set dynamic selection defaults on initial payload stream intake
        const repoNames = Object.keys(repos);
        if (repoNames.length > 0) {
          setSelectedRepo((prevRepo) => {
            const nextRepo = prevRepo || repoNames[0];

            // Auto sync active PR selection focus state
            setSelectedPR((prevPR) => {
              const currentRepoPRs = repos[nextRepo] || [];
              if (!prevPR && currentRepoPRs.length > 0) return currentRepoPRs[0];
              return currentRepoPRs.find((p) => p.number === prevPR?.number) || currentRepoPRs[0] || null;
            });

            return nextRepo;
          });
        }
      } catch (err) {
        console.error("Failed to parse incoming stream data:", err);
      }
    });

    eventSource.onerror = () => {
      setIsHealthy(false);
    };

    // Clean up connections natively when UI component unmounts
    return () => {
      eventSource.close();
    };
  }, []);

  const repoNames = Object.keys(state.repositories);

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-50 font-sans flex flex-col selection:bg-emerald-500/30">
      {/* Upper Navbar */}
      <nav className="flex items-center justify-between px-6 py-4 border-b border-zinc-800 bg-zinc-900/50">
        <div className="flex items-center gap-4">
          <h1 className="text-md font-bold tracking-tight text-white">PR Oracle Command Panel</h1>
          <span className="bg-zinc-800 text-emerald-400 font-mono text-[10px] px-2 py-0.5 rounded border border-zinc-700 font-bold">SSE STREAM ACTIVE</span>
        </div>

        <div className="flex items-center gap-4">
          <button
            onClick={() => setShowPolicyModal(true)}
            className="bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 text-zinc-200 text-xs px-3 py-1.5 rounded-lg transition-colors"
          >
            🛡️ View Global Policies
          </button>

          <div className="flex items-center gap-2 bg-zinc-950 px-3 py-1.5 rounded-full border border-zinc-800 text-xs">
            <span className={`h-2 w-2 rounded-full ${isHealthy ? "bg-green-400 shadow-[0_0_8px_#22c55e]" : "bg-red-500 animate-pulse"}`} />
            <span className="text-zinc-400 font-mono">{isHealthy ? "Live Connection" : "Offline"}</span>
          </div>
        </div>
      </nav>

      {/* Main Grid Interface */}
      <main className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-6 p-6 h-[calc(100vh-5rem)] overflow-hidden">
        {/* Connected Repos selection rail */}
        <section className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden flex flex-col h-full shadow-md lg:col-span-1">
          <div className="px-4 py-2.5 border-b border-zinc-800 bg-zinc-800/20">
            <h2 className="text-xs font-bold tracking-wider text-zinc-400 uppercase font-mono">📁 Connected Repos</h2>
          </div>
          <div className="p-3 flex flex-col gap-2 overflow-y-auto custom-scrollbar flex-1">
            {repoNames.length === 0 ? (
              <div className="text-xs text-zinc-600 italic text-center pt-8">Waiting for webhooks...</div>
            ) : (
              repoNames.map((name) => (
                <button
                  key={name}
                  onClick={() => {
                    setSelectedRepo(name);
                    setSelectedPR(state.repositories[name]?.[0] || null);
                  }}
                  className={`w-full text-left p-3 rounded-lg border text-xs font-mono transition-all flex justify-between items-center ${selectedRepo === name ? "bg-zinc-800 border-zinc-600 text-white" : "bg-zinc-900/40 border-zinc-800 text-zinc-400 hover:bg-zinc-800/40"
                    }`}
                >
                  <span>📦 {name}</span>
                  <span className="bg-zinc-950 text-zinc-400 text-[10px] px-1.5 py-0.5 rounded-full border border-zinc-800">
                    {state.repositories[name]?.length || 0}
                  </span>
                </button>
              ))
            )}
          </div>
        </section>

        {/* PR Review History stream */}
        <section className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden flex flex-col shadow-md h-full lg:col-span-1">
          <div className="px-4 py-2.5 border-b border-zinc-800 bg-zinc-800/20">
            <h2 className="text-xs font-bold tracking-wider text-zinc-400 uppercase font-mono">⏱️ PR Review History</h2>
          </div>
          <div className="p-2 flex flex-col gap-2 overflow-y-auto custom-scrollbar flex-1">
            {selectedRepo && state.repositories[selectedRepo]?.map((pr, idx) => (
              <button
                key={idx}
                onClick={() => setSelectedPR(pr)}
                className={`w-full text-left p-3 rounded-lg border flex flex-col gap-1.5 transition-all ${selectedPR?.number === pr.number ? "bg-zinc-800 border-zinc-600" : "bg-zinc-900/50 border-zinc-800 text-zinc-300 hover:bg-zinc-800/30"
                  }`}
              >
                <div className="flex justify-between items-center w-full gap-2">
                  <span className="text-xs font-bold truncate text-zinc-100 flex-1">#{pr.number} {pr.title}</span>
                  <span className={`text-[9px] font-mono font-bold px-1.5 py-0.5 rounded ${pr.verdict.includes("FAILED") ? "bg-red-500/10 text-red-400 border border-red-500/20" : "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"}`}>
                    {pr.verdict.includes("FAILED") ? "FAIL" : "PASS"}
                  </span>
                </div>
                <div className="flex justify-between text-[10px] text-zinc-500 font-mono w-full">
                  <span>👤 @{pr.author}</span>
                  <span>⏰ {pr.timestamp}</span>
                </div>
              </button>
            ))}
          </div>
        </section>

        {/* Dynamic Focus Content View Display Card */}
        <section className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden flex flex-col shadow-md h-full lg:col-span-2">
          <div className="px-4 py-2.5 border-b border-zinc-800 bg-zinc-800/20">
            <h2 className="text-xs font-bold tracking-wider text-zinc-400 uppercase font-mono">🤖 Agent Verdict Summary</h2>
          </div>
          <div className="p-5 flex-1 overflow-auto bg-zinc-950/60 custom-scrollbar font-mono text-xs text-zinc-300 whitespace-pre-wrap leading-relaxed">
            {selectedPR ? (
              <div>
                <div className="border-b border-zinc-800 pb-3 mb-3 text-zinc-500 text-[11px]">
                  <div className="font-bold text-zinc-200 text-sm mb-1">#{selectedPR.number} {selectedPR.title}</div>
                  <div>Committer: @{selectedPR.author} | Stream Log: {selectedPR.timestamp}</div>
                </div>
                {selectedPR.verdict.replace(/\[STATUS:\s?\w+\]/, "").trim()}
              </div>
            ) : (
              <div className="text-zinc-600 italic flex items-center justify-center h-full">Select an audit item to read telemetry feedback maps.</div>
            )}
          </div>
        </section>
      </main>

      {/* Global Policy Overlay Modal */}
      {showPolicyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-6">
          <div className="bg-zinc-900 border border-zinc-800 rounded-xl w-full max-w-4xl max-h-[85vh] flex flex-col shadow-2xl overflow-hidden">
            <div className="px-6 py-4 border-b border-zinc-800 bg-zinc-800/20 flex justify-between items-center">
              <h3 className="text-sm font-bold uppercase tracking-wider text-zinc-300 font-mono">Global Agent Blueprint Guidelines</h3>
              <button onClick={() => setShowPolicyModal(false)} className="text-zinc-500 hover:text-zinc-300 font-mono text-xs bg-zinc-950 border border-zinc-800 px-2 py-1 rounded">✕ CLOSE</button>
            </div>
            <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-6 overflow-y-auto custom-scrollbar flex-1 bg-zinc-950/40">
              <div>
                <h4 className="text-xs font-bold font-mono uppercase tracking-wider text-blue-400 mb-2">🧠 Identity Context (SOUL.md)</h4>
                <pre className="text-xs text-zinc-300 bg-zinc-950 p-4 border border-zinc-800/60 rounded-lg whitespace-pre-wrap leading-relaxed font-mono">{state.soul}</pre>
              </div>
              <div>
                <h4 className="text-xs font-bold font-mono uppercase tracking-wider text-amber-400 mb-2">🛡️ Corporate Guardrails (RULES.md)</h4>
                <pre className="text-xs text-zinc-300 bg-zinc-950 p-4 border border-zinc-800/60 rounded-lg whitespace-pre-wrap leading-relaxed font-mono">{state.rules}</pre>
              </div>
            </div>
          </div>
        </div>
      )}

      <style dangerouslySetInnerHTML={{ __html: `.custom-scrollbar::-webkit-scrollbar { width: 4px; } .custom-scrollbar::-webkit-scrollbar-thumb { background: rgba(63, 63, 70, 0.4); border-radius: 9px; }` }} />
    </div>
  );
}