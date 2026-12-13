"use client";

import { CheckCircle, Loader2, AlertCircle, Sparkles } from "lucide-react";
import type { Step, Card } from "@/types/chat";
import ThinkingCard from "./ThinkingCard";

interface StepIndicatorProps {
  steps: Step[];
  cards?: Card[];
  summary?: string;
  isStreaming?: boolean;
}

/** Map card types to step ids that generated them */
function cardStepId(card: Card): string | null {
  if (card.type === "design_summary") return "summarize_design";
  if (card.type === "image_analysis") return "analyze_image";
  return null;
}

function formatElapsed(seconds?: number): string {
  if (seconds === undefined || seconds === null) return "";
  if (seconds < 60) return `+${seconds.toFixed(1)}s`;
  const m = Math.floor(seconds / 60);
  const s = (seconds % 60).toFixed(0);
  return `+${m}m${s}s`;
}

export default function StepIndicator({
  steps,
  cards,
  summary,
  isStreaming,
}: StepIndicatorProps) {
  if (steps.length === 0) return null;

  // Group cards by step id
  const cardsByStep: Record<string, Card[]> = {};
  if (cards) {
    for (const card of cards) {
      const sid = cardStepId(card);
      if (sid) {
        if (!cardsByStep[sid]) cardsByStep[sid] = [];
        cardsByStep[sid].push(card);
      }
    }
  }

  return (
    <div className="timeline-container my-3">
      {steps.map((step, idx) => {
        const isLast = idx === steps.length - 1;
        const isRunning = step.status === "running";
        const isDone = step.status === "done";
        const isError = step.status === "error";
        const stepCards = cardsByStep[step.id] || [];

        // Truncate long step content for concise display
        const maxContentLen = 200;
        let displayContent = step.content || "";
        const isTruncated = displayContent.length > maxContentLen;
        if (isTruncated && !isRunning) {
          displayContent = displayContent.slice(0, maxContentLen).trimEnd() + "…";
        }

        return (
          <div key={step.id} className="timeline-item flex">
            {/* Center column: dot + line */}
            <div className="timeline-track flex flex-col items-center shrink-0">
              {/* Dot */}
              <div
                className={`timeline-dot w-3.5 h-3.5 rounded-full flex items-center justify-center shrink-0 border-2 ${
                  isRunning
                    ? "border-violet-400 bg-violet-500/20 timeline-dot-pulse"
                    : isDone
                    ? "border-emerald-400 bg-emerald-500/20"
                    : "border-red-400 bg-red-500/20"
                }`}
              >
                {isRunning && (
                  <div className="w-1.5 h-1.5 rounded-full bg-violet-400" />
                )}
                {isDone && (
                  <div className="w-1.5 h-1.5 rounded-full bg-emerald-400" />
                )}
                {isError && (
                  <div className="w-1.5 h-1.5 rounded-full bg-red-400" />
                )}
              </div>
              {/* Connecting line */}
              {(!isLast || summary) && (
                <div className="timeline-line w-px flex-1 min-h-[16px] bg-gradient-to-b from-white/[0.1] to-white/[0.04]" />
              )}
            </div>

            {/* Right column: label + content */}
            <div className="timeline-content pl-3 pb-4 min-w-0 flex-1">
              {/* Step label row */}
              <div className="flex items-center gap-1.5">
                {isRunning && (
                  <Loader2 className="w-3 h-3 text-violet-400 animate-spin" />
                )}
                {isDone && (
                  <CheckCircle className="w-3 h-3 text-emerald-400" />
                )}
                {isError && (
                  <AlertCircle className="w-3 h-3 text-red-400" />
                )}
                <span
                  className={`text-xs font-medium ${
                    isRunning
                      ? "text-violet-300"
                      : isDone
                      ? "text-gray-300"
                      : "text-red-300"
                  }`}
                >
                  {step.label}
                </span>
              </div>

              {/* Step thinking content */}
              {displayContent && (
                <p className="text-[11px] text-gray-500 leading-relaxed mt-1 whitespace-pre-wrap">
                  {displayContent}
                  {isRunning && isStreaming && (
                    <span className="inline-block w-1 h-3 bg-violet-400 animate-pulse ml-0.5 rounded-sm align-middle" />
                  )}
                </p>
              )}

              {/* Description (shown when no thinking content, e.g. done summary) */}
              {step.description && !step.content && (
                <p className="text-[11px] text-gray-600 mt-0.5">
                  {step.description}
                </p>
              )}

              {/* Description (shown below content) */}
              {step.description && step.content && (
                <p className="text-[10px] text-gray-600 mt-0.5 italic">
                  {step.description}
                </p>
              )}

              {/* Cards associated with this step */}
              {stepCards.map((card, ci) => (
                <div key={ci} className="mt-1.5">
                  <ThinkingCard card={card} />
                </div>
              ))}
            </div>
          </div>
        );
      })}

      {/* Summary card at the end of the timeline */}
      {summary && (
        <div className="timeline-item">
          <div className="timeline-summary glass-card rounded-xl p-3 mt-1">
            <div className="flex items-center gap-1.5 mb-1.5">
              <Sparkles className="w-3.5 h-3.5 text-violet-400" />
              <span className="text-xs font-semibold bg-gradient-to-r from-violet-300 to-blue-300 bg-clip-text text-transparent">
                Summary
              </span>
            </div>
            <p className="text-[11px] text-gray-300 leading-relaxed">
              {summary}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
