"use client";

import { useState } from "react";
import {
  FileCode2,
  FileJson,
  FileType,
  File,
  FolderOpen,
  Folder,
} from "lucide-react";
import type { GeneratedFile } from "@/hooks/useSSE";

interface FileExplorerProps {
  files: GeneratedFile[];
  selectedPath: string | null;
  onSelectFile: (path: string) => void;
}

function getFileIcon(name: string) {
  if (name.endsWith(".tsx") || name.endsWith(".ts")) return <FileCode2 className="w-4 h-4 text-blue-400" />;
  if (name.endsWith(".json")) return <FileJson className="w-4 h-4 text-yellow-400" />;
  if (name.endsWith(".css")) return <FileType className="w-4 h-4 text-pink-400" />;
  if (name.endsWith(".html")) return <FileCode2 className="w-4 h-4 text-orange-400" />;
  return <File className="w-4 h-4 text-gray-400" />;
}

interface TreeNode {
  name: string;
  path?: string;
  children: TreeNode[];
}

function buildTree(files: GeneratedFile[]): TreeNode[] {
  const root: TreeNode = { name: "", children: [] };

  for (const file of files) {
    const parts = file.path.split("/");
    let current = root;

    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      let child = current.children.find((c) => c.name === part);

      if (!child) {
        child = {
          name: part,
          path: i === parts.length - 1 ? file.path : undefined,
          children: [],
        };
        current.children.push(child);
      }
      current = child;
    }
  }

  return root.children;
}

function TreeItem({
  node,
  depth,
  selectedPath,
  onSelectFile,
}: {
  node: TreeNode;
  depth: number;
  selectedPath: string | null;
  onSelectFile: (path: string) => void;
}) {
  const [open, setOpen] = useState(true);
  const isFile = !!node.path;
  const isSelected = node.path === selectedPath;

  return (
    <div>
      <button
        onClick={() => node.path ? onSelectFile(node.path) : setOpen(!open)}
        aria-expanded={isFile ? undefined : open}
        aria-current={isSelected || undefined}
        title={node.name}
        className="tree-item"
        style={{ paddingLeft: `${depth * 16 + 8}px` }}
      >
        {isFile ? (
          getFileIcon(node.name)
        ) : open ? (
          <FolderOpen className="w-4 h-4 text-yellow-500" />
        ) : (
          <Folder className="w-4 h-4 text-yellow-500" />
        )}
        <span className="truncate">{node.name}</span>
      </button>
      {!isFile && open &&
        node.children.map((child) => (
          <TreeItem
            key={child.name}
            node={child}
            depth={depth + 1}
            selectedPath={selectedPath}
            onSelectFile={onSelectFile}
          />
        ))}
    </div>
  );
}

export default function FileExplorer({ files, selectedPath, onSelectFile }: FileExplorerProps) {
  const tree = buildTree(files);

  return (
    <div className="h-full overflow-y-auto py-2 file-tree">
      {files.length === 0 ? (
        <p className="empty p-4">
          Generated files will appear here.
        </p>
      ) : (
        tree.map((node) => (
          <TreeItem
            key={node.name}
            node={node}
            depth={0}
            selectedPath={selectedPath}
            onSelectFile={onSelectFile}
          />
        ))
      )}
    </div>
  );
}
