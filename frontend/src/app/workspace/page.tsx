"use client";

import { useEffect, useState } from "react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import { Download, ExternalLink, FolderTree, Monitor, Workflow } from "lucide-react";
import { useSSE } from "@/hooks/useSSE";
import { Brand, ThemeSwitch } from "@/components/Brand";
import ChatPanel from "@/components/ChatPanel";
import WorkspacePanel from "@/components/WorkspacePanel";
import "./workspace.css";

type View = "build" | "preview" | "files";

export default function WorkspacePage() {
  const [sessionId, setSessionId] = useState("");
  const [initial, setInitial] = useState<{prompt?: string; images?: string[]}>({});
  const [view, setView] = useState<View>("build");
  const sse = useSSE(sessionId || null);

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("sessionId");
    if (!id) {
      window.location.replace("/");
      return;
    }
    setSessionId(id);
    try {
      setInitial(JSON.parse(sessionStorage.getItem(`session_${id}`) || "{}"));
    } catch {}

    const cleanup = () => navigator.sendBeacon(`/api/session/${id}/close`);
    window.addEventListener("beforeunload", cleanup);
    return () => window.removeEventListener("beforeunload", cleanup);
  }, []);

  const files = sse.files.length;
  const tab = (name: View, label: string, Icon: typeof Workflow, selected = view === name) => (
    <button aria-pressed={selected}
      onClick={() => setView(name)}>
      <Icon size={17} aria-hidden />{label}
      {name === "preview" && sse.previewUrl && <span className="ready-dot" title="Preview ready"><span className="sr-only"> ready</span></span>}
      {name === "files" && <span className="count">{files}</span>}
    </button>
  );

  return (
    <main className="workspace" data-view={view}>
      <header className="row workspace-header">
        <Brand />
        <div className="workspace-actions">
          {sse.backendUrl && (
            <a href={`${sse.backendUrl}/docs`} target="_blank" rel="noopener noreferrer" aria-label="Open API docs" title="Open API docs">
              <ExternalLink size={17} aria-hidden /><span>API docs</span>
            </a>
          )}
          {files > 0 && sse.status === "ready" && (
            <a href={`/api/download/${sessionId}`} aria-label="Download ZIP" title="Download ZIP" className="download" download>
              <Download size={17} aria-hidden /><span>Download ZIP</span>
            </a>
          )}
          <ThemeSwitch />
        </div>
      </header>

      <nav className="view-tabs mobile-tabs" aria-label="Workspace">
        {tab("build", "Build", Workflow)}
        {tab("preview", "Preview", Monitor)}
        {tab("files", "Files", FolderTree)}
      </nav>
      <div className="flex-1 min-h-0">
        <PanelGroup direction="horizontal">
          <Panel defaultSize={36} minSize={29} maxSize={65} className="build-panel">
            <h1 className="panel-heading"><Workflow size={18} aria-hidden />Build timeline</h1>
            <ChatPanel sse={sse} sessionId={sessionId} initialPrompt={initial.prompt} initialImages={initial.images} />
          </Panel>

          <PanelResizeHandle className="resize-handle" />

          <Panel className="output-panel" defaultSize={64} minSize={35}>
            <nav className="view-tabs desktop-tabs" aria-label="Output">
              {tab("preview", "Preview", Monitor, view !== "files")}
              {tab("files", "Files", FolderTree)}
            </nav>
            <WorkspacePanel files={sse.files} previewUrl={sse.previewUrl} showFiles={view === "files"}
              error={!!sse.error || (!sse.isGenerating && sse.status === "ready" && !sse.previewUrl)} />
          </Panel>
        </PanelGroup>
      </div>
    </main>
  );
}
