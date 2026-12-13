"use client";

import { useState, useRef, useEffect } from "react";
import { Send, Paperclip, Loader2, ImagePlus, Sparkles } from "lucide-react";
import type { ChatMessage } from "@/types/chat";
import type { SSEState } from "@/hooks/useSSE";
import MessageBubble from "./MessageBubble";
import StepIndicator from "./StepIndicator";

interface ChatPanelProps {
  sse: SSEState;
  sessionId: string;
  initialPrompt?: string;
  initialImages?: string[];
}

export default function ChatPanel({
  sse,
  sessionId,
  initialPrompt,
  initialImages,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const [attachedFiles, setAttachedFiles] = useState<File[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const [localMessages, setLocalMessages] = useState<ChatMessage[]>([]);

  // Build initial user message from the prompt that started this session
  useEffect(() => {
    if (initialPrompt && localMessages.length === 0) {
      setLocalMessages([
        {
          id: "initial",
          role: "user",
          content: initialPrompt,
          images: initialImages,
          timestamp: Date.now(),
        },
      ]);
    }
  }, [initialPrompt]);

  // Auto-scroll on new messages or streaming
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [sse.messages, sse.currentAiMessage, localMessages]);

  // Merge local user messages + SSE AI messages
  const allMessages: ChatMessage[] = [];
  let aiIdx = 0;
  for (const local of localMessages) {
    allMessages.push(local);
    // After each user message, add the corresponding AI response if available
    if (aiIdx < sse.messages.length) {
      allMessages.push(sse.messages[aiIdx]);
      aiIdx++;
    }
  }
  // Add any remaining AI messages
  while (aiIdx < sse.messages.length) {
    allMessages.push(sse.messages[aiIdx]);
    aiIdx++;
  }

  const handleSend = async () => {
    const text = input.trim();
    if (!text || sse.isGenerating) return;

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

    // Add user message locally
    const userMsg: ChatMessage = {
      id: `user_${Date.now()}`,
      role: "user",
      content: text,
      images: imagesB64.length > 0 ? imagesB64 : undefined,
      timestamp: Date.now(),
    };
    setLocalMessages((prev) => [...prev, userMsg]);
    setInput("");
    setAttachedFiles([]);

    // Send follow-up to backend
    try {
      await fetch(`/api/chat/${sessionId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          images: imagesB64.length > 0 ? imagesB64 : null,
        }),
      });
    } catch (err) {
      console.error("Follow-up failed:", err);
    }
  };

  return (
    <div className="h-full flex flex-col">
      {/* Messages area */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto px-4 py-4 space-y-1"
      >
        {allMessages.map((msg) => (
          <MessageBubble key={msg.id} message={msg} />
        ))}

        {/* Streaming AI message */}
        {sse.currentAiMessage && (
          <div className="mb-4">
            <div className="flex gap-3">
              <div className="w-7 h-7 rounded-full flex items-center justify-center shrink-0 bg-white/[0.05] border border-white/[0.08]">
                <Sparkles className="w-3.5 h-3.5 text-violet-400" />
              </div>
              <div className="max-w-[85%] rounded-2xl px-4 py-3 bg-white/[0.03] border border-white/[0.06]">
                {sse.currentAiMessage.steps &&
                  sse.currentAiMessage.steps.length > 0 && (
                    <StepIndicator
                      steps={sse.currentAiMessage.steps}
                      cards={sse.currentAiMessage.cards}
                      summary={sse.currentAiMessage.summary}
                      isStreaming
                    />
                  )}

                {!sse.currentAiMessage.content &&
                  (!sse.currentAiMessage.steps ||
                    sse.currentAiMessage.steps.length === 0) && (
                    <div className="flex items-center gap-2 text-xs text-gray-500">
                      <Loader2 className="w-3 h-3 animate-spin" />
                      Thinking...
                    </div>
                  )}
              </div>
            </div>
          </div>
        )}

        {/* Error display */}
        {sse.error && (
          <div className="mx-10 p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-xs text-red-300">
            {sse.error}
          </div>
        )}
      </div>

      {/* Input bar */}
      <div className="border-t border-white/[0.06] p-3">
        {/* Attached file badges */}
        {attachedFiles.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-2">
            {attachedFiles.map((f, i) => (
              <span
                key={i}
                className="flex items-center gap-1 text-[10px] text-violet-300 bg-violet-500/10 border border-violet-500/20 rounded-full px-2 py-0.5"
              >
                <ImagePlus className="w-2.5 h-2.5" />
                {f.name}
                <button
                  onClick={() =>
                    setAttachedFiles((prev) => prev.filter((_, j) => j !== i))
                  }
                  className="ml-0.5 text-gray-500 hover:text-red-400"
                >
                  &times;
                </button>
              </span>
            ))}
          </div>
        )}

        <div className="glass-card glow-input rounded-xl flex items-end gap-2 px-3 py-2">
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
          <button
            onClick={() => fileInputRef.current?.click()}
            className="p-1.5 text-gray-500 hover:text-violet-400 transition-colors shrink-0"
            title="Attach image"
          >
            <Paperclip className="w-4 h-4" />
          </button>
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              sse.isGenerating
                ? "Generating..."
                : "Ask for changes..."
            }
            rows={1}
            className="flex-1 bg-transparent text-sm text-gray-100 placeholder-gray-500 focus:outline-none resize-none leading-relaxed max-h-24"
            disabled={sse.isGenerating}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
          />
          <button
            onClick={handleSend}
            disabled={sse.isGenerating || !input.trim()}
            className="w-7 h-7 rounded-full btn-glow flex items-center justify-center shrink-0 disabled:opacity-40"
          >
            {sse.isGenerating ? (
              <Loader2 className="w-3.5 h-3.5 text-white animate-spin" />
            ) : (
              <Send className="w-3.5 h-3.5 text-white" />
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
