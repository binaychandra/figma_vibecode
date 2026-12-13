"use client";

import { useRef, useEffect, useState } from "react";
import { ChevronDown, ChevronUp, Terminal } from "lucide-react";

interface LogConsoleProps {
  logs: string[];
}

export default function LogConsole({ logs }: LogConsoleProps) {
  const [collapsed, setCollapsed] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <div className="border-t border-white/[0.06] bg-[rgba(10,10,20,0.8)] backdrop-blur-sm">
      {/* Header */}
      <button
        onClick={() => setCollapsed(!collapsed)}
        className="w-full flex items-center justify-between px-4 py-2 hover:bg-white/[0.03] transition-colors"
      >
        <div className="flex items-center gap-2">
          <Terminal className="w-4 h-4 text-gray-500" />
          <span className="text-xs font-medium text-gray-400">
            Logs ({logs.length})
          </span>
        </div>
        {collapsed ? (
          <ChevronUp className="w-4 h-4 text-gray-500" />
        ) : (
          <ChevronDown className="w-4 h-4 text-gray-500" />
        )}
      </button>

      {/* Log output */}
      {!collapsed && (
        <div
          ref={scrollRef}
          className="h-40 overflow-y-auto px-4 pb-2 font-mono text-xs"
        >
          {logs.length === 0 ? (
            <p className="text-gray-600 py-2">No logs yet...</p>
          ) : (
            logs.map((log, i) => (
              <div
                key={i}
                className={`py-0.5 ${
                  log.startsWith("WARN:")
                    ? "text-yellow-400"
                    : log.startsWith("ERR:")
                    ? "text-red-400"
                    : "text-gray-400"
                }`}
              >
                <span className="text-gray-600 mr-2 select-none">{String(i + 1).padStart(3, " ")}</span>
                {log}
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
