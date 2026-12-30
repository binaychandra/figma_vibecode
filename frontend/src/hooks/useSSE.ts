"use client";

import { useEffect, useState } from "react";
import type { ChatMessage, Card, Step } from "@/types/chat";

export interface GeneratedFile {
  path: string;
  content: string;
}

export interface SSEState {
  status: string;
  messages: ChatMessage[];
  currentAiMessage: ChatMessage | null;
  steps: Step[];
  files: GeneratedFile[];
  previewUrl: string;
  backendUrl: string;
  error: string;
  isDone: boolean;
  isGenerating: boolean;
}

let _msgId = 0;
function nextMsgId() {
  return `msg_${++_msgId}`;
}

function finishMessage(message: ChatMessage, fileCount: number, error: string): ChatMessage {
  return {
    ...message,
    fileCount,
    error,
    steps: message.steps?.map(step => step.status === "running"
      ? { ...step, status: "error", description: "Step interrupted" }
      : step),
  };
}

export function useSSE(sessionId: string | null): SSEState {
  const [state, setState] = useState<SSEState>({
    status: "connecting",
    messages: [],
    currentAiMessage: null,
    steps: [],
    files: [],
    previewUrl: "",
    backendUrl: "",
    error: "",
    isDone: false,
    isGenerating: false,
  });

  useEffect(() => {
    if (!sessionId) return;

    const es = new EventSource(`/api/stream/${sessionId}`);

    es.addEventListener("status", (e) => {
      setState((prev) => ({ ...prev, status: e.data }));
    });

    es.addEventListener("message_start", () => {
      setState((prev) => ({
        ...prev,
        isGenerating: true,
        error: "",
        currentAiMessage: {
          id: nextMsgId(),
          role: "ai",
          content: "",
          cards: [],
          steps: prev.steps, // The initial input step can arrive before message_start.
          timestamp: Date.now(),
        },
      }));
    });

    es.addEventListener("thinking", (e) => {
      setState((prev) => {
        if (!prev.currentAiMessage) return prev;
        // Try to parse as JSON {token, step_id} — fallback to plain string
        let token = e.data;
        let stepId: string | null = null;
        try {
          const parsed = JSON.parse(e.data);
          if (parsed.token !== undefined) {
            token = parsed.token;
            stepId = parsed.step_id || null;
          }
        } catch {
          // plain string — legacy format
        }

        // Only append to the matching step's content (no duplication in main content)
        let updatedSteps = prev.currentAiMessage.steps || [];
        if (stepId) {
          updatedSteps = updatedSteps.map((s) =>
            s.id === stepId && s.status === "running" ? { ...s, content: (s.content || "") + token } : s
          );
        }

        return {
          ...prev,
          currentAiMessage: {
            ...prev.currentAiMessage,
            steps: updatedSteps,
          },
        };
      });
    });

    es.addEventListener("design_summary", (e) => {
      const data = JSON.parse(e.data);
      const card: Card = {
        type: "design_summary",
        title: "Design Analysis",
        summary: data.summary,
        detail: data.raw_tree,
      };
      setState((prev) => {
        if (!prev.currentAiMessage) return prev;
        return {
          ...prev,
          currentAiMessage: {
            ...prev.currentAiMessage,
            cards: [...(prev.currentAiMessage.cards || []), card],
          },
        };
      });
    });

    es.addEventListener("image_analysis", (e) => {
      const data = JSON.parse(e.data);
      const card: Card = {
        type: "image_analysis",
        title: "Image Analysis",
        summary: data.summary,
        detail: data.details,
      };
      setState((prev) => {
        if (!prev.currentAiMessage) return prev;
        return {
          ...prev,
          currentAiMessage: {
            ...prev.currentAiMessage,
            cards: [...(prev.currentAiMessage.cards || []), card],
          },
        };
      });
    });

    es.addEventListener("step", (e) => {
      const step: Step = JSON.parse(e.data);
      setState((prev) => {
        // A retry starts a new row. Only its running row receives the result.
        const steps = [...(prev.currentAiMessage?.steps ?? prev.steps)];
        const index = steps.findIndex(s => s.id === step.id && s.status === "running");
        if (index < 0) steps.push(step);
        else steps[index] = { ...steps[index], ...step };
        return {
          ...prev,
          steps,
          currentAiMessage: prev.currentAiMessage && { ...prev.currentAiMessage, steps },
        };
      });
    });

    es.addEventListener("summary", (e) => {
      try {
        const { text } = JSON.parse(e.data);
        setState((prev) => {
          if (!prev.currentAiMessage) return prev;
          return {
            ...prev,
            currentAiMessage: { ...prev.currentAiMessage, summary: text },
          };
        });
      } catch {}
    });

    es.addEventListener("file", (e) => {
      const file: GeneratedFile = JSON.parse(e.data);
      setState((prev) => {
        // Update or add file
        const existing = prev.files.findIndex((f) => f.path === file.path);
        const newFiles = [...prev.files];
        if (existing >= 0) {
          newFiles[existing] = file;
        } else {
          newFiles.push(file);
        }
        return { ...prev, files: newFiles };
      });
    });

    es.addEventListener("preview", (e) => {
      const { url } = JSON.parse(e.data);
      setState((prev) => ({ ...prev, previewUrl: url }));
    });

    es.addEventListener("backend_preview", (e) => {
      const { url } = JSON.parse(e.data);
      setState((prev) => ({ ...prev, backendUrl: url }));
    });

    es.addEventListener("log", (e) => {
      // Logs are now embedded in step indicators, just track status
      setState((prev) => ({ ...prev, status: e.data }));
    });

    es.addEventListener("generation_done", () => {
      setState(prev => {
        const message = prev.currentAiMessage;
        return {
          ...prev,
          messages: message ? [...prev.messages, finishMessage(message, prev.files.length, prev.error)] : prev.messages,
          currentAiMessage: null,
          isGenerating: false,
          status: "ready",
          steps: [],
        };
      });
    });

    es.addEventListener("done", () => {
      setState((prev) => ({ ...prev, isDone: true, status: "ready", isGenerating: false }));
      es.close();
    });

    es.onerror = event => {
      // Server-sent "error" messages leave the stream open for follow-ups.
      if (event instanceof MessageEvent) {
        setState(prev => ({ ...prev, error: event.data }));
        return;
      }
      setState((prev) => ({
        ...prev,
        error: prev.error || "Connection lost. Return home to start a new build.",
        currentAiMessage: prev.currentAiMessage && finishMessage(prev.currentAiMessage, prev.files.length, "Connection lost"),
        isDone: true,
        isGenerating: false,
      }));
      es.close();
    };

    return () => {
      es.close();
    };
  }, [sessionId]);

  return state;
}
