"use client";

import { useState } from "react";
import { Eye, FolderTree, Download, ExternalLink } from "lucide-react";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import FileExplorer from "./FileExplorer";
import FileViewer from "./FileViewer";
import PreviewFrame from "./PreviewFrame";
import type { GeneratedFile } from "@/hooks/useSSE";

interface WorkspacePanelProps {
  files: GeneratedFile[];
  previewUrl: string;
  backendUrl?: string;
  sessionId: string;
}

type Tab = "preview" | "files";

export default function WorkspacePanel({ files, previewUrl, backendUrl, sessionId }: WorkspacePanelProps) {
  const [activeTab, setActiveTab] = useState<Tab>("preview");
  const [selectedFile, setSelectedFile] = useState<string | null>(null);

  const selectedContent = files.find((f) => f.path === selectedFile)?.content || "";

  const handleDownload = () => {
    window.open(`/api/download/${sessionId}`, "_blank");
  };

  return (
    <div className="h-full flex flex-col">
      {/* Tab bar */}
      {/* <div className="flex border-b border-white/[0.06] bg-[rgba(15,15,25,0.6)] backdrop-blur-sm"> */}
      <div className="flex border-b border-white/[0.06] bg-[rgba(15,15,25,0.95)]">
        <button
          onClick={() => setActiveTab("preview")}
          className={`flex items-center gap-2 px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
            activeTab === "preview"
              ? "border-violet-500 text-white"
              : "border-transparent text-gray-500 hover:text-gray-300"
          }`}
        >
          <Eye className="w-4 h-4" />
          Preview
        </button>
        <button
          onClick={() => setActiveTab("files")}
          className={`flex items-center gap-2 px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
            activeTab === "files"
              ? "border-violet-500 text-white"
              : "border-transparent text-gray-500 hover:text-gray-300"
          }`}
        >
          <FolderTree className="w-4 h-4" />
          Files ({files.length})
        </button>
        {files.length > 0 && (
          <div className="flex items-center gap-1 ml-auto">
            {backendUrl && (
              <a
                href={`${backendUrl}/docs`}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-emerald-400 hover:text-emerald-300 transition-colors"
                title="Open API Docs (Swagger)"
              >
                <ExternalLink className="w-4 h-4" />
                API Docs
              </a>
            )}
            <button
              onClick={handleDownload}
              className="flex items-center gap-2 px-4 py-2 text-sm font-medium text-gray-400 hover:text-white transition-colors"
              title="Download as ZIP"
            >
              <Download className="w-4 h-4" />
              Download
            </button>
          </div>
        )}
      </div>

      {/* Tab content */}
      <div className="flex-1 overflow-hidden">
        {activeTab === "preview" ? (
          <PreviewFrame previewUrl={previewUrl} />
        ) : (
          <PanelGroup direction="horizontal">
            <Panel defaultSize={30} minSize={20}>
              <FileExplorer
                files={files}
                selectedPath={selectedFile}
                onSelectFile={setSelectedFile}
              />
            </Panel>
            <PanelResizeHandle className="w-px bg-white/[0.06] hover:bg-violet-500/60 transition-colors" />
            <Panel defaultSize={70} minSize={30}>
              {selectedFile ? (
                <FileViewer path={selectedFile} content={selectedContent} />
              ) : (
                <div className="h-full flex items-center justify-center text-gray-600 text-sm bg-[#282c34]">
                  Select a file to view its contents
                </div>
              )}
            </Panel>
          </PanelGroup>
        )}
      </div>
    </div>
  );
}
