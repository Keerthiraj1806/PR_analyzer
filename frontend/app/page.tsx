"use client";

import { useEffect, useState } from "react";

interface PullRequestLog {
  number: string;
  title: string;
  author: string;
  timestamp: string;
  verdict: string;
  diff?: string;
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
  const [activeTab, setActiveTab] = useState<"verdict" | "diff">("verdict");

  useEffect(() => {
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

        const repoNames = Object.keys(repos);
        if (repoNames.length > 0) {
          setSelectedRepo((prevRepo) => {
            const nextRepo = prevRepo || repoNames[0];

            setSelectedPR((prevPR) => {
              const currentRepoPRs = repos[nextRepo] || [];
              if (!prevPR && currentRepoPRs.length > 0) return currentRepoPRs[0];
              return currentRepoPRs.find((p) => p.number === prevPR?.number) || currentRepoPRs[0] || null;
            });

            return nextRepo;
          });
        }
      } catch (err) {
        console.error("Stream parsing exception:", err);
      }
    });

    eventSource.onerror = () => { setIsHealthy(false); };
    return () => { eventSource.close(); };
  }, []);

  const triggerMockAuditSimulation = async () => {
    try {
      await fetch("http://localhost:8000/webhook", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-GitHub-Event": "pull_request"
        },
        body: JSON.stringify({
          action: "opened",
          repository: { name: "production-payment-gateway" },
          number: Math.floor(Math.random() * 900 + 100).toString(),
          title: "Migrated transaction tokens to env parameters",
          author: "keerthiraj",
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          diff: "diff --git a/src/gateway.ts b/src/gateway.ts\n--- a/src/gateway.ts\n+++ b/src/gateway.ts\n@@ -4,2 +4,3 @@\n-const secret = \"gsk_live_secret_key_prod_abc123\";\n+const secret = process.env.PAYMENT_GATEWAY_SECRET;\n+console.log(\"Initialization success\");"
        })
      });
    } catch (err) {
      console.error("Simulation trigger drop exception:", err);
    }
  };

  const repoNames = Object.keys(state.repositories);

  const renderDiffViewer = (diffText: string = "") => {
    if (!diffText || diffText.trim() === "") {
      return (
        <div className="flex flex-col items-center justify-center p-8 border border-dashed border-zinc-800 rounded-xl bg-zinc-950/40 text-center">
          <span className="text-xl mb-2">📄</span>
          <div className="text-xs font-mono text-zinc-500">
            No raw diff stored for this legacy log snapshot.
          </div>
        </div>
      );
    }

    return (
      <div className="bg-zinc-950 rounded-lg border border-zinc-800 font-mono text-[11px] overflow-hidden select-text leading-relaxed shadow-inner">
        {diffText.split("\n").map((line, index) => {
          let rowClass = "text-zinc-400 bg-transparent px-4";

          if (line.startsWith("+") && !line.startsWith("+++")) {
            rowClass = "bg-emerald-950/40 text-emerald-400 border-l-2 border-emerald-500 px-4 font-medium";
          } else if (line.startsWith("-") && !line.startsWith("---")) {
            rowClass = "bg-red-950/30 text-red-400 border-l-2 border-red-500 px-4 font-medium";
          } else if (line.startsWith("@@")) {
            rowClass = "bg-blue-950/20 text-blue-400 font-bold px-4 py-1 border-y border-zinc-900";
          } else if (line.startsWith("diff --git") || line.startsWith("index")) {
            rowClass = "bg-zinc-900/60 text-zinc-300 font-bold px-4 py-1 border-b border-zinc-800";
          }

          return (
            <div key={index} className={`${rowClass} whitespace-pre-wrap min-h-[1.5rem] flex items-center hover:bg-zinc-900/10 transition-colors`}>
              <span className="text-zinc-600 select-none w-8 inline-block text-right pr-3 font-light border-r border-zinc-900/60 mr-3">{index + 1}</span>
              <span className="flex-1 font-mono">{line}</span>
            </div>
          );
        })}
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-50 font-sans flex flex-col selection:bg-emerald-500/30">

      {/* Top Header */}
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
          <button
            onClick={triggerMockAuditSimulation}
            className="bg-emerald-600 hover:bg-emerald-500 text-white font-mono font-bold text-xs px-3 py-1.5 rounded-lg transition-all shadow-[0_0_12px_rgba(16,185,129,0.2)]"
          >
            ⚡ Run Live Audit Sim
          </button>

          <div className="flex items-center gap-2 bg-zinc-950 px-3 py-1.5 rounded-full border border-zinc-800 text-xs">
            <span className={`h-2 w-2 rounded-full ${isHealthy ? "bg-green-400 shadow-[0_0_8px_#22c55e]" : "bg-red-500 animate-pulse"}`} />
            <span className="text-zinc-400 font-mono">{isHealthy ? "Live Connection" : "Offline"}</span>
          </div>
        </div>
      </nav>

      {/* Workspace Panel */}
      <main className="flex-1 grid grid-cols-1 lg:grid-cols-4 gap-6 p-6 h-[calc(100vh-5rem)] overflow-hidden">

        {/* Repo Sidebar */}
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

        {/* PR History Column */}
        <section className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden flex flex-col shadow-md h-full lg:col-span-1">
          <div className="px-4 py-2.5 border-b border-zinc-800 bg-zinc-800/20">
            <h2 className="text-xs font-bold tracking-wider text-zinc-400 uppercase font-mono">⏱️ PR History</h2>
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

        {/* Unified Tabbed Work Area */}
        <section className="bg-zinc-900 rounded-xl border border-zinc-800 overflow-hidden flex flex-col shadow-md h-full lg:col-span-2">

          {/* Tab Selection Row */}
          <div className="flex border-b border-zinc-800 bg-zinc-900/40 p-1.5 justify-between items-center px-4">
            <div className="flex gap-2">
              <button
                onClick={() => setActiveTab("verdict")}
                className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium transition-all ${activeTab === "verdict" ? "bg-zinc-800 border border-zinc-700 text-white shadow-sm" : "text-zinc-400 hover:text-zinc-200"
                  }`}
              >
                🤖 Agent Verdict
              </button>
              <button
                onClick={() => setActiveTab("diff")}
                className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium transition-all flex items-center gap-1.5 ${activeTab === "diff" ? "bg-zinc-800 border border-zinc-700 text-white shadow-sm" : "text-zinc-400 hover:text-zinc-200"
                  }`}
              >
                💻 Code Diff
              </button>
            </div>
            <span className="text-[10px] font-mono text-zinc-500 uppercase tracking-wider">Review Analytics</span>
          </div>

          {/* Active Panel View Body */}
          <div className="p-5 flex-1 overflow-auto bg-zinc-950/40 custom-scrollbar">
            {selectedPR ? (
              <div className="h-full flex flex-col">
                <div className="border-b border-zinc-800 pb-3 mb-4 text-zinc-500 text-[11px] font-mono">
                  <div className="font-bold text-zinc-200 text-sm font-sans mb-1">#{selectedPR.number} {selectedPR.title}</div>
                  <div>Audited Submitter: @{selectedPR.author} | Sync Timestamp: {selectedPR.timestamp}</div>
                </div>

                {activeTab === "verdict" ? (
                  <pre className="text-xs text-zinc-300 font-mono whitespace-pre-wrap leading-relaxed">
                    {selectedPR.verdict.replace(/\[STATUS:\s?\w+\]/, "").trim()}
                  </pre>
                ) : (
                  <div className="flex-1 overflow-y-auto custom-scrollbar">
                    {renderDiffViewer(selectedPR.diff)}
                  </div>
                )}
              </div>
            ) : (
              <div className="text-zinc-600 italic flex items-center justify-center h-full font-mono text-xs">
                Select an engineering audit item row from the ledger to unlock payload streaming metrics.
              </div>
            )}
          </div>
        </section>
      </main>

      {/* Global Policy Overlay Modal Component */}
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

      <style dangerouslySetInnerHTML={{ __html: `.custom-scrollbar::-webkit-scrollbar { width: 4px; height: 4px; } .custom-scrollbar::-webkit-scrollbar-thumb { background: rgba(63, 63, 70, 0.4); border-radius: 9px; }` }} />
    </div>
  );
}