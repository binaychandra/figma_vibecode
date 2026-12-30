"use client";

import { useState } from "react";
import type { ChatMessage } from "@/types/chat";
import StepIndicator from "./StepIndicator";
import ImageLightbox from "./ImageLightbox";

export default function MessageBubble({ message, streaming }: { message: ChatMessage; streaming?: boolean }) {
  const [lightboxSrc, setLightboxSrc] = useState<string | null>(null);

  if (message.role === "ai") {
    return <StepIndicator steps={message.steps ?? []} cards={message.cards} summary={message.summary}
      error={message.error} fileCount={message.fileCount} isStreaming={streaming} />;
  }

  return (
    <div className="brief">
      {!!message.images?.length && (
        <div className="attachments">
          {message.images.map((image, i) => (
            <button key={i} onClick={() => setLightboxSrc(`data:image/png;base64,${image}`)}>
              <img src={`data:image/png;base64,${image}`} alt={`View attached image ${i + 1}`} width="100" height="70" />
            </button>
          ))}
        </div>
      )}
      <p><span className="sr-only">You asked — </span>{message.content}</p>
      {lightboxSrc && <ImageLightbox src={lightboxSrc} onClose={() => setLightboxSrc(null)} />}
    </div>
  );
}
