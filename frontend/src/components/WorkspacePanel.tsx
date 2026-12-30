"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { ArrowLeft } from "lucide-react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import FileExplorer from "./FileExplorer";
import PreviewFrame from "./PreviewFrame";
import type { GeneratedFile } from "@/hooks/useSSE";

const FileViewer = dynamic(() => import("./FileViewer"), {
  loading: () => <p className="p-4" role="status">Opening file…</p>,
});

interface WorkspacePanelProps {
  files: GeneratedFile[];
  previewUrl: string;
  showFiles: boolean;
  error: boolean;
}

export default function WorkspacePanel({ files, previewUrl, showFiles, error }: WorkspacePanelProps) {
  const [selectedFile, setSelectedFile] = useState<string | null>(null);
  const file = files.find(f => f.path === selectedFile);

  return (
    <div className="output">
      <div hidden={showFiles} className="h-full">
        <PreviewFrame previewUrl={previewUrl} error={error} />
      </div>
      {showFiles && (
        <PanelGroup direction="horizontal" className={file ? "reading" : "browsing"}>
          <Panel defaultSize={30} minSize={20} className="explorer">
            <FileExplorer files={files} selectedPath={selectedFile} onSelectFile={setSelectedFile} />
          </Panel>
          <PanelResizeHandle className="resize-handle" />
          <Panel defaultSize={70} minSize={30} className="reader">
            {file ? (
              <>
                <button className="back-files" onClick={() => setSelectedFile(null)}><ArrowLeft size={17} aria-hidden />All files</button>
                <div className="flex-1 min-h-0"><FileViewer path={file.path} content={file.content} /></div>
              </>
            ) : <p className="empty">Select a file to view its contents</p>}
          </Panel>
        </PanelGroup>
      )}
    </div>
  );
}
