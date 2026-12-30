"use client";

import { useState, useRef, useEffect } from "react";
import { ArrowUp, Paperclip, LoaderCircle } from "lucide-react";
import type { ChatMessage } from "@/types/chat";
import type { SSEState } from "@/hooks/useSSE";
import { Attachment, readImages } from "./Attachments";
import MessageBubble from "./MessageBubble";

interface ChatPanelProps {
  sse: SSEState;
  sessionId: string;
  initialPrompt?: string;
  initialImages?: string[];
}

export default function ChatPanel({ sse, sessionId, initialPrompt, initialImages }: ChatPanelProps) {
  const [input, setInput] = useState("");
  const [images, setImages] = useState<File[]>([]);
  const fileInput = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const follow = useRef(true);
  const [requests, setRequests] = useState<ChatMessage[]>([]);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  // Follow the stream until the reader scrolls up to inspect an earlier step.
  useEffect(() => {
    const list = scrollRef.current;
    if (list && follow.current) list.scrollTop = list.scrollHeight;
  }, [sse.messages, sse.currentAiMessage, requests, sse.error, error]);

  const busy = sending || sse.isGenerating || sse.status === "connecting" && !sse.isDone;
  const warning = error || (sse.messages.at(-1)?.error === sse.error ? "" : sse.error);
  const disabled = busy || sse.isDone;
  const responses = sse.currentAiMessage ? [...sse.messages, sse.currentAiMessage] : sse.messages;
  const messages: ChatMessage[] = [];
  if (initialPrompt) {
    messages.push({ id: "initial", role: "user", content: initialPrompt, images: initialImages, timestamp: 0 });
  }
  responses.forEach((response, i) => {
    messages.push(response);
    if (requests[i]) messages.push(requests[i]);
  });

  async function send() {
    const text = input.trim();
    if (!text || disabled) return;
    setSending(true);
    setError("");
    try {
      const encoded = await readImages(images);
      const response = await fetch(`/api/chat/${sessionId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, images: encoded.length ? encoded : null }),
      });
      if (!response.ok) throw new Error(response.status === 409
        ? "The previous build is still finishing. Try again in a moment."
        : "Couldn’t send changes. Check your connection and try again.");
      follow.current = true;
      setRequests(prev => [...prev, { id: `user_${prev.length}`, role: "user", content: text, images: encoded, timestamp: Date.now() }]);
      setInput("");
      setImages([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn’t send changes. Please try again.");
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <div ref={scrollRef} className="chat-scroll" onScroll={e => {
        const el = e.currentTarget;
        follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
      }}>
        {messages.map(msg => <MessageBubble key={msg.id} message={msg} streaming={msg === sse.currentAiMessage && !sse.isDone} />)}
        {!responses.length && !sse.error && <p className="connecting" role="status"><LoaderCircle size={16} className="animate-spin" aria-hidden />Connecting to build…</p>}
        {warning && <p role="alert" className="warning">{warning}</p>}
      </div>
      <div className="chat-footer">
        {images.length > 0 && <div className="attachments">
          {images.map((file, i) => <Attachment key={i} file={file} disabled={disabled} remove={() => setImages(images.filter((_, j) => j !== i))} />)}
        </div>}
        <form className="change-form" onSubmit={e => { e.preventDefault(); send(); }}>
          <input ref={fileInput} type="file" accept="image/*" multiple hidden onChange={e => {
            setImages([...images, ...Array.from(e.target.files || [])]);
            e.target.value = "";
          }} />
          <button type="button" className="icon-button" onClick={() => fileInput.current?.click()} disabled={disabled} aria-label="Attach images" title="Attach images">
            <Paperclip size={18} aria-hidden />
          </button>
          <textarea aria-label="Request changes" maxLength={10000} value={input} disabled={disabled} rows={1}
            placeholder={sse.isDone ? "Session closed" : busy ? "Building…" : "Ask for changes…"}
            onChange={e => setInput(e.target.value)} onKeyDown={e => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && !matchMedia("(pointer: coarse)").matches) {
                e.preventDefault();
                send();
              }
            }} />
          <button type="submit" className="primary" disabled={disabled || !input.trim()} aria-label="Send changes" title="Send changes">
            {busy ? <LoaderCircle size={19} className="animate-spin" aria-hidden /> : <ArrowUp size={19} aria-hidden />}
          </button>
        </form>
      </div>
    </>
  );
}
