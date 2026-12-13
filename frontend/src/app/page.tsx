"use client";

import { useState, useRef } from "react";
import { useRouter } from "next/navigation";
import {
  Sparkles,
  Figma,
  ArrowRight,
  Loader2,
  Paperclip,
  Import,
  Globe,
  Zap,
  ImagePlus,
  FileText,
} from "lucide-react";

const QUICK_PROMPTS = [
  "PDF Viewer",
  "Confetti Animation",
  "Calculator",
  "Tic Tac Toe Game",
  "Task Manager",
  "Dashboard",
];

export default function HomePage() {
  const router = useRouter();
  const [prompt, setPrompt] = useState("");
  const [figmaUrl, setFigmaUrl] = useState("");
  const [showFigma, setShowFigma] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [attachedFiles, setAttachedFiles] = useState<File[]>([]);
  const [prdFile, setPrdFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const prdInputRef = useRef<HTMLInputElement>(null);

  const handleGenerate = async () => {
    if (!prompt.trim()) return;
    setLoading(true);
    setError("");

    try {
      // Convert attached files to base64
      let imagesB64: string[] = [];
      if (attachedFiles.length > 0) {
        imagesB64 = await Promise.all(
          attachedFiles.map(
            (f) =>
              new Promise<string>((resolve) => {
                const reader = new FileReader();
                reader.onload = () => {
                  const b64 = (reader.result as string).split(",")[1];
                  resolve(b64);
                };
                reader.readAsDataURL(f);
              })
          )
        );
      }

      // Read PRD file as text if attached
      let prdContent: string | null = null;
      if (prdFile) {
        prdContent = await new Promise<string>((resolve) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result as string);
          reader.readAsText(prdFile);
        });
      }

      const res = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: prompt.trim(),
          figma_url: figmaUrl.trim() || null,
          images: imagesB64.length > 0 ? imagesB64 : null,
          prd_content: prdContent,
        }),
      });

      if (!res.ok) {
        throw new Error("Failed to start generation");
      }

      const data = await res.json();

      // Store prompt + images in sessionStorage for workspace to read
      sessionStorage.setItem(
        `session_${data.session_id}`,
        JSON.stringify({
          prompt: prompt.trim(),
          images: imagesB64,
        })
      );

      router.push(`/workspace/?sessionId=${encodeURIComponent(data.session_id)}`);
    } catch (e: any) {
      setError(e.message || "Something went wrong");
      setLoading(false);
    }
  };

  return (
    <div className="relative min-h-screen flex flex-col items-center justify-center px-4 overflow-hidden">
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

      {/* ── Content ── */}
      <div className="relative z-10 flex flex-col items-center w-full max-w-3xl">
        {/* Badge pill */}
        <div className="shimmer-badge flex items-center gap-2 px-4 py-1.5 rounded-full border border-violet-500/20 mb-8">
          <Zap className="w-3.5 h-3.5 text-yellow-400" />
          <span className="text-xs font-medium text-gray-300 tracking-wide">
            AI powered Web app builder
          </span>
        </div>

        {/* Headline — App name */}
        <h1 className="text-center text-5xl sm:text-6xl md:text-7xl font-bold leading-tight mb-6 tracking-tight">
          <span className="bg-gradient-to-b from-white via-gray-200 to-gray-400 bg-clip-text text-transparent">
            Figma
          </span>
          <span className="italic text-red-500 drop-shadow-[0_0_25px_rgba(239,68,68,0.6)]">
            flow
          </span>
        </h1>
        <p className="text-gray-400 text-base mb-8 max-w-lg text-center">
          Design to code in seconds — paste a Figma link or describe your app.
        </p>

        {/* ── Main input card (matte glass) ── */}
        {/* Hidden file inputs */}
        <input
          ref={fileInputRef}
          type="file"
          accept="image/*"
          multiple
          className="hidden"
          onChange={(e) => {
            if (e.target.files) {
              setAttachedFiles(Array.from(e.target.files));
            }
          }}
        />
        <input
          ref={prdInputRef}
          type="file"
          accept=".md,.txt"
          className="hidden"
          onChange={(e) => {
            if (e.target.files?.[0]) {
              setPrdFile(e.target.files[0]);
            }
          }}
        />

        <div className="glass-card glow-input w-full rounded-2xl p-1 mb-5">
          <div className="px-4 pt-4 pb-2">
            <textarea
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Create a calculator app with a modern UI style"
              rows={2}
              className="w-full bg-transparent text-gray-100 placeholder-gray-500 text-sm focus:outline-none resize-none leading-relaxed"
              disabled={loading}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleGenerate();
                }
              }}
            />
          </div>

          {/* Attached file badges */}
          {attachedFiles.length > 0 && (
            <div className="flex flex-wrap gap-2 px-4 pb-2">
              {attachedFiles.map((f, i) => (
                <span
                  key={i}
                  className="flex items-center gap-1 text-xs text-violet-300 bg-violet-500/10 border border-violet-500/20 rounded-full px-2.5 py-0.5"
                >
                  <ImagePlus className="w-3 h-3" />
                  {f.name}
                  <button
                    onClick={() => setAttachedFiles((prev) => prev.filter((_, j) => j !== i))}
                    className="ml-1 text-gray-500 hover:text-red-400"
                  >
                    &times;
                  </button>
                </span>
              ))}
            </div>
          )}

          {/* Bottom row: actions */}
          <div className="flex items-center justify-between px-4 pb-3">
            <div className="flex items-center gap-3">
              <button
                onClick={() => fileInputRef.current?.click()}
                className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-violet-400 transition-colors"
              >
                <Paperclip className="w-3.5 h-3.5" />
                Attach
              </button>
              <button
                onClick={() => setShowFigma(!showFigma)}
                className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-violet-400 transition-colors"
              >
                <Figma className="w-3.5 h-3.5" />
                Import
              </button>
            </div>

            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1.5 text-xs text-gray-500">
                <Globe className="w-3.5 h-3.5" />
                Public
              </div>
              <button
                onClick={handleGenerate}
                disabled={loading || !prompt.trim()}
                className="w-8 h-8 rounded-full btn-glow flex items-center justify-center disabled:opacity-40"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 text-white animate-spin" />
                ) : (
                  <ArrowRight className="w-4 h-4 text-white" />
                )}
              </button>
            </div>
          </div>
        </div>

        {/* Figma URL + PRD upload (collapsible) */}
        {showFigma && (
          <div className="w-full mb-5 animate-in slide-in-from-top-2 space-y-3">
            <div className="glass-card glow-input rounded-xl flex items-center gap-3 px-4 py-2.5">
              <Figma className="w-4 h-4 text-gray-500 shrink-0" />
              <input
                type="url"
                value={figmaUrl}
                onChange={(e) => setFigmaUrl(e.target.value)}
                placeholder="Paste Figma URL (optional)"
                className="flex-1 bg-transparent text-sm text-gray-100 placeholder-gray-500 focus:outline-none"
                disabled={loading}
              />
            </div>

            {/* PRD document upload */}
            <div className="glass-card glow-input rounded-xl flex items-center gap-3 px-4 py-2.5">
              <FileText className="w-4 h-4 text-gray-500 shrink-0" />
              {prdFile ? (
                <span className="flex items-center gap-2 text-sm text-violet-300">
                  {prdFile.name}
                  <button
                    onClick={() => setPrdFile(null)}
                    className="text-gray-500 hover:text-red-400 text-xs"
                  >
                    &times;
                  </button>
                </span>
              ) : (
                <button
                  onClick={() => prdInputRef.current?.click()}
                  className="text-sm text-gray-500 hover:text-violet-400 transition-colors"
                  disabled={loading}
                >
                  Upload PRD document (.md) — optional
                </button>
              )}
            </div>
          </div>
        )}

        {/* Quick prompt chips */}
        <div className="flex flex-wrap items-center justify-center gap-2 mb-8">
          {QUICK_PROMPTS.map((qp) => (
            <button
              key={qp}
              onClick={() => setPrompt(qp)}
              className="chip px-3.5 py-1.5 rounded-full text-xs text-gray-400 font-medium"
            >
              {qp}
            </button>
          ))}
        </div>

        {/* Error */}
        {error && (
          <p className="text-red-400 text-sm mb-4 bg-red-400/10 border border-red-400/20 rounded-lg px-4 py-2">
            {error}
          </p>
        )}

        {/* Subtitle text */}
        <p className="text-center text-gray-500 text-sm max-w-xl leading-relaxed">
          Platform designed to be your{" "}
          <span className="text-gray-300 font-medium">
            personal AI-powered companion
          </span>{" "}
          for creating stunning full-stack{" "}
          <span className="text-gray-300 font-medium">
            websites, templates, boilerplates, and components
          </span>{" "}
          using Next.js and Tailwind CSS.
        </p>

        <p className="text-center text-gray-600 text-xs mt-4">
          Press Enter to generate &middot; React + Vite + TypeScript + Tailwind
        </p>
      </div>
    </div>
  );
}
