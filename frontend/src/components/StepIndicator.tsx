"use client";

import { useEffect, useState } from "react";
import { AlertCircle, Check, ChevronDown, Clock3, FileCode2, LoaderCircle } from "lucide-react";
import type { Step, Card } from "@/types/chat";
import ThinkingCard from "./ThinkingCard";

interface StepIndicatorProps {
  steps: Step[];
  cards?: Card[];
  summary?: string;
  fileCount?: number;
  isStreaming?: boolean;
  error?: string;
}

function elapsed(seconds: number) {
  if (seconds < 60) return `+${seconds.toFixed(1)}s`;
  return `+${Math.floor(seconds / 60)}m ${Math.floor(seconds % 60)}s`;
}

function RunningTime() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - start) / 1000)), 1000);
    return () => clearInterval(timer);
  }, []);
  return <span className="active-label">{seconds < 2 ? "Running" : `${seconds}s`}</span>;
}

function TimelineStep({ step, card }: { step: Step; card?: Card }) {
  const [open, setOpen] = useState<boolean>();
  const running = step.status === "running";
  const failed = step.status === "error";
  const expanded = open ?? (running || failed);
  const hasDetails = !!(card || step.content || step.description);
  const Icon = running ? LoaderCircle : failed ? AlertCircle : Check;
  const heading = (
    <>
      <span className="step-mark"><Icon size={16} aria-hidden className={running ? "animate-spin" : ""} /></span>
      <span className="step-label">
        <span className="sr-only">{running ? "In progress" : failed ? "Failed" : "Complete"} — </span>
        {step.label}
      </span>
      {running ? <RunningTime /> : step.elapsed != null && (
        <span className="elapsed" title="Elapsed from the start of this build">{elapsed(step.elapsed)}</span>
      )}
      {hasDetails && <ChevronDown size={15} className="disclosure" aria-hidden />}
    </>
  );

  return (
    <li className={`step ${step.status}`}>
      {hasDetails ? (
        <button className="step-heading" aria-expanded={expanded} onClick={() => setOpen(!expanded)}>
          {heading}
        </button>
      ) : <div className="step-heading">{heading}</div>}
      {hasDetails && expanded && (
        <div className="step-details">
          {card ? <ThinkingCard card={card} /> : step.content && <p>{step.content}</p>}
          {step.description && <p>{step.description}</p>}
        </div>
      )}
    </li>
  );
}

export default function StepIndicator({ steps, cards, summary, fileCount, isStreaming, error }: StepIndicatorProps) {
  const last = steps[steps.length - 1];
  const hasError = !!error || steps.some((step, i) => step.status === "error" && !steps.slice(i + 1).some(s => s.id === step.id && s.status === "done"));
  const heading = isStreaming ? "Building" : hasError ? "Build finished with errors" : "Build complete";

  return (
    <section className="timeline">
      <div className="timeline-heading">
        <h2 role="status">{heading}<span className="sr-only">{isStreaming && last ? ` — ${last.label}` : ""}</span></h2>
        {isStreaming && !last && <LoaderCircle size={16} className="animate-spin" aria-hidden />}
        {!isStreaming && last?.elapsed != null && <span><Clock3 size={14} aria-hidden />{elapsed(last.elapsed).slice(1)}</span>}
      </div>
      <ol>
        {steps.map((step, i) => (
          <TimelineStep key={`${step.id}-${i}`} step={step}
            card={cards?.find(card => step.id === (card.type === "design_summary" ? "summarize_design" : "analyze_image"))} />
        ))}
      </ol>
      {error && <p className="warning">{error}</p>}
      {(summary || !!fileCount) && (
        <div className="summary">
          {summary && <p>{summary}</p>}
          {!!fileCount && <span><FileCode2 size={15} aria-hidden />{fileCount} project file{fileCount === 1 ? "" : "s"}</span>}
        </div>
      )}
    </section>
  );
}
