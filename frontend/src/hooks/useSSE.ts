"use client";

import { useEffect, useRef, useState, useCallback } from "react";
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

  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!sessionId) return;

    const es = new EventSource(`/api/stream/${sessionId}`);
    eventSourceRef.current = es;

    es.addEventListener("status", (e) => {
      setState((prev) => ({ ...prev, status: e.data }));
    });

    es.addEventListener("message_start", () => {
      setState((prev) => ({
        ...prev,
        isGenerating: true,
        currentAiMessage: {
          id: nextMsgId(),
          role: "ai",
          content: "",
          cards: [],
          steps: [],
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
            s.id === stepId ? { ...s, content: (s.content || "") + token } : s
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

    es.addEventListener("token", (e) => {
      setState((prev) => {
        // Tokens go to code output, not the AI message content
        return prev;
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
        const existing = prev.steps.findIndex((s) => s.id === step.id);
        const newSteps = [...prev.steps];
        if (existing >= 0) {
          // Preserve accumulated content when updating status
          newSteps[existing] = { ...newSteps[existing], ...step, content: newSteps[existing].content || step.content };
        } else {
          newSteps.push(step);
        }
        // Also update steps in current AI message
        const currentMsg = prev.currentAiMessage;
        if (currentMsg) {
          const msgSteps = [...(currentMsg.steps || [])];
          const idx = msgSteps.findIndex((s) => s.id === step.id);
          if (idx >= 0) {
            msgSteps[idx] = { ...msgSteps[idx], ...step, content: msgSteps[idx].content || step.content };
          } else {
            msgSteps.push(step);
          }
          return {
            ...prev,
            steps: newSteps,
            currentAiMessage: { ...currentMsg, steps: msgSteps },
          };
        }
        return { ...prev, steps: newSteps };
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

    es.addEventListener("message_end", () => {
      setState((prev) => {
        if (!prev.currentAiMessage) return prev;
        const finalMsg: ChatMessage = {
          ...prev.currentAiMessage,
          fileCount: prev.files.length,
        };
        return {
          ...prev,
          messages: [...prev.messages, finalMsg],
          currentAiMessage: null,
        };
      });
    });

    es.addEventListener("generation_done", () => {
      setState((prev) => ({
        ...prev,
        isGenerating: false,
        status: "ready",
        // Reset steps for next generation
        steps: [],
      }));
    });

    es.addEventListener("error", (e) => {
      const msg = e instanceof MessageEvent ? e.data : "Generation failed";
      setState((prev) => ({ ...prev, error: msg, isGenerating: false }));
    });

    es.addEventListener("done", () => {
      setState((prev) => ({ ...prev, isDone: true, status: "ready", isGenerating: false }));
      es.close();
    });

    es.onerror = () => {
      setState((prev) => ({
        ...prev,
        error: prev.error || "Connection lost",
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
