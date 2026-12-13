"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import { ArrowLeft, Sparkles } from "lucide-react";
import { useSSE } from "@/hooks/useSSE";
import ChatPanel from "@/components/ChatPanel";
import WorkspacePanel from "@/components/WorkspacePanel";

export default function WorkspacePage() {
  const [sessionId, setSessionId] = useState("");
  const router = useRouter();
  const sse = useSSE(sessionId || null);

  // Read initial prompt and images from sessionStorage
  const [initialPrompt, setInitialPrompt] = useState("");
  const [initialImages, setInitialImages] = useState<string[]>([]);

  useEffect(() => {
    setSessionId(new URLSearchParams(window.location.search).get("sessionId") || "");
  }, []);

  useEffect(() => {
    if (!sessionId) return;
    try {
      const stored = sessionStorage.getItem(`session_${sessionId}`);
      if (stored) {
        const data = JSON.parse(stored);
        setInitialPrompt(data.prompt || "");
        setInitialImages(data.images || []);
      }
    } catch {}
  }, [sessionId]);

  // Cleanup sandbox on page leave
  useEffect(() => {
    if (!sessionId) return;
    const cleanup = () => {
      navigator.sendBeacon(`/api/session/${sessionId}/close`);
    };
    window.addEventListener("beforeunload", cleanup);
    return () => window.removeEventListener("beforeunload", cleanup);
  }, [sessionId]);

  return (
    <div className="h-screen flex flex-col relative overflow-hidden">
      {/* ── Slow blurry wave background ── */}
      <div className="wave-bg">
        <svg viewBox="0 0 2400 800" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="waveGrad1" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(244,63,94,0.45)" />
              <stop offset="50%" stopColor="rgba(168,85,247,0.4)" />
              <stop offset="100%" stopColor="rgba(59,130,246,0.45)" />
            </linearGradient>
            <linearGradient id="waveGrad2" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(251,113,133,0.35)" />
              <stop offset="50%" stopColor="rgba(139,92,246,0.3)" />
              <stop offset="100%" stopColor="rgba(99,102,241,0.35)" />
            </linearGradient>
          </defs>
          <path d="M0,400 C200,300 400,500 600,400 C800,300 1000,500 1200,400 C1400,300 1600,500 1800,400 C2000,300 2200,500 2400,400 L2400,800 L0,800 Z" fill="url(#waveGrad1)" />
          <path d="M0,500 C200,420 400,580 600,500 C800,420 1000,580 1200,500 C1400,420 1600,580 1800,500 C2000,420 2200,580 2400,500 L2400,800 L0,800 Z" fill="url(#waveGrad2)" />
        </svg>
        <svg className="wave-layer-2" viewBox="0 0 2400 800" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="waveGrad3" x1="100%" y1="0%" x2="0%" y2="0%">
              <stop offset="0%" stopColor="rgba(244,63,94,0.35)" />
              <stop offset="40%" stopColor="rgba(192,38,211,0.3)" />
              <stop offset="100%" stopColor="rgba(59,130,246,0.35)" />
            </linearGradient>
            <linearGradient id="waveGrad4" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(251,113,133,0.25)" />
              <stop offset="60%" stopColor="rgba(99,102,241,0.25)" />
              <stop offset="100%" stopColor="rgba(37,99,235,0.3)" />
            </linearGradient>
          </defs>
          <path d="M0,450 C300,350 500,550 800,450 C1100,350 1300,550 1600,450 C1900,350 2100,550 2400,450 L2400,800 L0,800 Z" fill="url(#waveGrad3)" />
          <path d="M0,550 C250,480 500,620 750,550 C1000,480 1250,620 1500,550 C1750,480 2000,620 2400,550 L2400,800 L0,800 Z" fill="url(#waveGrad4)" />
        </svg>
        <svg className="wave-layer-3" viewBox="0 0 2400 800" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="waveGrad5" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="rgba(225,29,72,0.3)" />
              <stop offset="50%" stopColor="rgba(168,85,247,0.25)" />
              <stop offset="100%" stopColor="rgba(37,99,235,0.3)" />
            </linearGradient>
          </defs>
          <path d="M0,350 C400,250 600,500 1000,380 C1400,260 1800,520 2400,380 L2400,800 L0,800 Z" fill="url(#waveGrad5)" />
        </svg>
      </div>

      {/* ── Animated background glow orbs ── */}
      <div
        className="glow-orb"
        style={{
          width: 500,
          height: 500,
          top: "-10%",
          left: "-5%",
          background: "radial-gradient(circle, rgba(99,102,241,0.4) 0%, transparent 70%)",
          animationDelay: "0s",
        }}
      />
      <div
        className="glow-orb"
        style={{
          width: 600,
          height: 600,
          bottom: "-15%",
          right: "-10%",
          background: "radial-gradient(circle, rgba(139,92,246,0.35) 0%, transparent 70%)",
          animationDelay: "3s",
        }}
      />
      <div
        className="glow-orb"
        style={{
          width: 300,
          height: 300,
          top: "20%",
          right: "15%",
          background: "radial-gradient(circle, rgba(59,130,246,0.25) 0%, transparent 70%)",
          animationDelay: "5s",
        }}
      />

      {/* Top bar */}
      <div className="relative z-10 flex items-center gap-3 px-4 py-2 topbar-glass">
        <button
          onClick={() => router.push("/")}
          className="p-1.5 hover:bg-white/5 rounded-lg transition-colors"
          title="Back to home"
        >
          <ArrowLeft className="w-4 h-4 text-gray-400" />
        </button>
        <Sparkles className="w-5 h-5 text-violet-400" />
        <span className="text-sm font-medium">
          <span className="bg-gradient-to-r from-white to-gray-300 bg-clip-text text-transparent">Figma</span>
          <span className="italic text-red-500">flow</span>
        </span>
        <span className="text-xs text-gray-600 ml-auto font-mono">
          {sessionId.slice(0, 8)}
        </span>
      </div>

      {/* Split pane workspace */}
      <div className="relative z-10 flex-1 overflow-hidden">
        <PanelGroup direction="horizontal">
          {/* Left: Chat */}
          <Panel defaultSize={40} minSize={25}>
            <div className="h-full bg-[rgba(15,15,25,0.6)] backdrop-blur-sm border-r border-white/[0.06]">
              <ChatPanel
                sse={sse}
                sessionId={sessionId}
                initialPrompt={initialPrompt}
                initialImages={initialImages}
              />
            </div>
          </Panel>

          <PanelResizeHandle className="w-1 bg-white/[0.06] hover:bg-violet-500/60 transition-colors" />

          {/* Right: Preview + Files */}
          <Panel defaultSize={60} minSize={30}>
            <WorkspacePanel files={sse.files} previewUrl={sse.previewUrl} backendUrl={sse.backendUrl} sessionId={sessionId} />
          </Panel>
        </PanelGroup>
      </div>
    </div>
  );
}
