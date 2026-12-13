"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Figma, ImagePlus } from "lucide-react";
import type { Card } from "@/types/chat";

interface ThinkingCardProps {
  card: Card;
}

export default function ThinkingCard({ card }: ThinkingCardProps) {
  const [expanded, setExpanded] = useState(false);

  const Icon = card.type === "design_summary" ? Figma : ImagePlus;
  const borderColor =
    card.type === "design_summary"
      ? "border-violet-500/20"
      : "border-blue-500/20";
  const iconColor =
    card.type === "design_summary" ? "text-violet-400" : "text-blue-400";

  return (
    <div
      className={`glass-card rounded-xl border ${borderColor} overflow-hidden my-2`}
    >
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-2 px-3 py-2.5 hover:bg-white/[0.02] transition-colors"
      >
        <Icon className={`w-4 h-4 ${iconColor} shrink-0`} />
        <span className="text-xs font-medium text-gray-300 flex-1 text-left">
          {card.title}
        </span>
        {card.detail && (
          expanded ? (
            <ChevronDown className="w-3.5 h-3.5 text-gray-500" />
          ) : (
            <ChevronRight className="w-3.5 h-3.5 text-gray-500" />
          )
        )}
      </button>

      <div className="px-3 pb-2.5">
        <p className="text-xs text-gray-400 leading-relaxed whitespace-pre-wrap">
          {card.summary.length > 300 && !expanded
            ? card.summary.slice(0, 300) + "..."
            : card.summary}
        </p>
      </div>

      {expanded && card.detail && (
        <div className="border-t border-white/[0.04] px-3 py-2.5 max-h-60 overflow-y-auto">
          <pre className="text-[10px] text-gray-500 leading-relaxed whitespace-pre-wrap font-mono">
            {card.detail}
          </pre>
        </div>
      )}
    </div>
  );
}
