"use client";

import { useRef, useEffect } from "react";
import { Loader2, CheckCircle2, AlertCircle, Sparkles } from "lucide-react";

interface StreamingOutputProps {
  tokens: string;
  status: string;
  isDone: boolean;
  error: string;
}

const STATUS_LABELS: Record<string, { label: string; icon: React.ReactNode }> = {
  connecting: { label: "Connecting...", icon: <Loader2 className="w-4 h-4 animate-spin" /> },
  "Gathering context...": { label: "Gathering context", icon: <Loader2 className="w-4 h-4 animate-spin" /> },
  "Generating code...": { label: "Generating code", icon: <Sparkles className="w-4 h-4 animate-pulse" /> },
  "Creating sandbox...": { label: "Creating sandbox", icon: <Loader2 className="w-4 h-4 animate-spin" /> },
  ready: { label: "Ready", icon: <CheckCircle2 className="w-4 h-4 text-green-400" /> },
};

export default function StreamingOutput({ tokens, status, isDone, error }: StreamingOutputProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [tokens]);

  const statusInfo = STATUS_LABELS[status] || {
    label: status,
    icon: <Loader2 className="w-4 h-4 animate-spin" />,
  };

  return (
    <div className="flex flex-col h-full">
      {/* Status bar */}
      <div className="flex items-center gap-2 px-4 py-2 border-b border-white/[0.06] bg-[rgba(15,15,25,0.6)] backdrop-blur-sm">
        {error ? (
          <>
            <AlertCircle className="w-4 h-4 text-red-400" />
            <span className="text-sm text-red-400">Error</span>
          </>
        ) : (
          <>
            {statusInfo.icon}
            <span className="text-sm text-gray-300">{statusInfo.label}</span>
          </>
        )}
      </div>

      {/* Streaming content */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto p-4 font-mono text-sm leading-relaxed"
      >
        {error ? (
          <div className="p-3 bg-red-950/50 border border-red-800 rounded-lg text-red-300">
            {error}
          </div>
        ) : tokens ? (
          <pre className="whitespace-pre-wrap break-words text-gray-300">{tokens}</pre>
        ) : (
          <div className="flex items-center justify-center h-full text-gray-500">
            <div className="text-center">
              <Sparkles className="w-8 h-8 mx-auto mb-2 animate-pulse" />
              <p>Waiting for AI response...</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
