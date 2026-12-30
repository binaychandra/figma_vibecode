"use client";

import { useState } from "react";
import { RefreshCw, ExternalLink, Globe } from "lucide-react";

export default function PreviewFrame({ previewUrl, error }: { previewUrl: string; error: boolean }) {
  const [iframeKey, setIframeKey] = useState(0);

  if (!previewUrl) {
    return (
      <div className="empty preview-placeholder">
        <img src="/flow.svg" width="178" height="64" alt="" />
        <h2>{error ? "Preview unavailable" : "Preparing your preview"}</h2>
        <p>{error ? "Check the build timeline for details." : "Your app will appear here when the build is live."}</p>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      <div className="preview-bar">
        <Globe size={16} aria-hidden />
        <span className="flex-1 truncate">{previewUrl}</span>
        <button onClick={() => setIframeKey(k => k + 1)} className="icon-button" aria-label="Refresh preview" title="Refresh preview">
          <RefreshCw size={16} aria-hidden />
        </button>
        <a href={previewUrl} target="_blank" rel="noopener noreferrer" className="icon-button" aria-label="Open preview in a new tab" title="Open preview in a new tab">
          <ExternalLink size={16} aria-hidden />
        </a>
      </div>
      <iframe key={iframeKey} src={previewUrl} className="flex-1 w-full min-h-0 bg-white border-0"
        sandbox="allow-scripts allow-same-origin allow-forms allow-popups" title="App preview" />
    </div>
  );
}
