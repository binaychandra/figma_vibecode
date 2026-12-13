"use client";

import { useState } from "react";
import { RefreshCw, ExternalLink, Loader2, Globe } from "lucide-react";

interface PreviewFrameProps {
  previewUrl: string;
}

export default function PreviewFrame({ previewUrl }: PreviewFrameProps) {
  const [iframeKey, setIframeKey] = useState(0);

  if (!previewUrl) {
    return (
      <div className="h-full flex items-center justify-center bg-gray-950">
        <div className="text-center text-gray-500">
          <Globe className="w-12 h-12 mx-auto mb-3 animate-pulse" />
          <p className="text-sm">Preview will appear here once deployed...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col">
      {/* URL bar */}
      <div className="flex items-center gap-2 px-3 py-2 border-b border-gray-800 bg-gray-900/50">
        <Globe className="w-4 h-4 text-gray-500" />
        <div className="flex-1 bg-gray-800 rounded px-3 py-1 text-xs text-gray-400 truncate">
          {previewUrl}
        </div>
        <button
          onClick={() => setIframeKey((k) => k + 1)}
          className="p-1.5 hover:bg-gray-800 rounded transition-colors"
          title="Refresh preview"
        >
          <RefreshCw className="w-4 h-4 text-gray-400" />
        </button>
        <a
          href={previewUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="p-1.5 hover:bg-gray-800 rounded transition-colors"
          title="Open in new tab"
        >
          <ExternalLink className="w-4 h-4 text-gray-400" />
        </a>
      </div>

      {/* Iframe */}
      <div className="flex-1 bg-white overflow-hidden">
        <iframe
          key={iframeKey}
          src={previewUrl}
          className="border-0"
          style={{ width: "125%", height: "125%", transform: "scale(0.8)", transformOrigin: "0 0" }}
          sandbox="allow-scripts allow-same-origin allow-forms allow-popups"
          title="App Preview"
        />
      </div>
    </div>
  );
}
