"use client";

import { useState } from "react";
import { User, Sparkles, FileCode } from "lucide-react";
import type { ChatMessage } from "@/types/chat";
import StepIndicator from "./StepIndicator";
import ImageLightbox from "./ImageLightbox";

interface MessageBubbleProps {
  message: ChatMessage;
}

export default function MessageBubble({ message }: MessageBubbleProps) {
  const [lightboxSrc, setLightboxSrc] = useState<string | null>(null);
  const isUser = message.role === "user";

  return (
    <>
      <div className={`flex gap-3 ${isUser ? "flex-row-reverse" : ""} mb-4`}>
        {/* Avatar */}
        <div
          className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 ${
            isUser
              ? "bg-violet-500/20 border border-violet-500/30"
              : "bg-white/[0.05] border border-white/[0.08]"
          }`}
        >
          {isUser ? (
            <User className="w-3.5 h-3.5 text-violet-400" />
          ) : (
            <Sparkles className="w-3.5 h-3.5 text-violet-400" />
          )}
        </div>

        {/* Bubble content */}
        <div
          className={`max-w-[85%] rounded-2xl px-4 py-3 ${
            isUser
              ? "bg-violet-500/10 border border-violet-500/20"
              : "bg-white/[0.03] border border-white/[0.06]"
          }`}
        >
          {/* User images */}
          {isUser && message.images && message.images.length > 0 && (
            <div className="flex flex-wrap gap-2 mb-2">
              {message.images.map((img, i) => (
                <img
                  key={i}
                  src={`data:image/png;base64,${img}`}
                  alt={`Attached ${i + 1}`}
                  className="w-[120px] h-[80px] object-cover rounded-lg cursor-pointer hover:opacity-80 transition-opacity border border-white/[0.08]"
                  onClick={() => setLightboxSrc(`data:image/png;base64,${img}`)}
                />
              ))}
            </div>
          )}

          {/* Text content — hide for AI messages that have timeline steps */}
          {message.content && !(
            !isUser && message.steps && message.steps.length > 0
          ) && (
            <p className="text-sm text-gray-200 leading-relaxed whitespace-pre-wrap">
              {message.content}
            </p>
          )}

          {/* Timeline steps (AI only) */}
          {!isUser && message.steps && message.steps.length > 0 && (
            <StepIndicator
              steps={message.steps}
              cards={message.cards}
              summary={message.summary}
            />
          )}

          {/* File count badge (AI only) */}
          {!isUser && message.fileCount && message.fileCount > 0 && (
            <div className="flex items-center gap-1.5 mt-2 text-[11px] text-emerald-400">
              <FileCode className="w-3 h-3" />
              {message.fileCount} file{message.fileCount > 1 ? "s" : ""} generated
            </div>
          )}
        </div>
      </div>

      {lightboxSrc && (
        <ImageLightbox src={lightboxSrc} onClose={() => setLightboxSrc(null)} />
      )}
    </>
  );
}
