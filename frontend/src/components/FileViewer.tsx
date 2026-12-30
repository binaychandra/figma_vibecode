"use client";

import { useMemo } from "react";
import CodeMirror from "@uiw/react-codemirror";
import { javascript } from "@codemirror/lang-javascript";
import { html } from "@codemirror/lang-html";
import { css } from "@codemirror/lang-css";
import { json } from "@codemirror/lang-json";
import { oneDark } from "@codemirror/theme-one-dark";
import { FileCode2 } from "lucide-react";

interface FileViewerProps {
  path: string;
  content: string;
}

function getLanguageExtension(path: string) {
  if (path.endsWith(".tsx") || path.endsWith(".ts") || path.endsWith(".jsx") || path.endsWith(".js"))
    return javascript({ jsx: true, typescript: path.endsWith(".tsx") || path.endsWith(".ts") });
  if (path.endsWith(".html")) return html();
  if (path.endsWith(".css")) return css();
  if (path.endsWith(".json")) return json();
  return javascript();
}

export default function FileViewer({ path, content }: FileViewerProps) {
  const extensions = useMemo(() => [getLanguageExtension(path)], [path]);

  return (
    <div className="h-full flex flex-col bg-[#282c34]">
      {/* File tab */}
      <div className="flex items-center gap-2 px-4 py-2 border-b border-gray-800 bg-[#282c34]">
        <FileCode2 className="w-4 h-4 text-gray-400" />
        <span className="truncate text-sm text-gray-300">{path}</span>
      </div>

      {/* Editor */}
      <div className="flex-1 overflow-hidden">
        <CodeMirror
          value={content}
          theme={oneDark}
          extensions={extensions}
          readOnly
          basicSetup={{
            lineNumbers: true,
            foldGutter: true,
            highlightActiveLine: false,
          }}
          height="100%"
          style={{ height: "100%" }}
        />
      </div>
    </div>
  );
}
