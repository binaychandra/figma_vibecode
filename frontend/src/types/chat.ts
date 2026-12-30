export interface Card {
  type: "design_summary" | "image_analysis";
  title: string;
  summary: string;
  detail?: string;
}

export interface Step {
  id: string;
  label: string;
  status: "running" | "done" | "error";
  elapsed?: number;       // seconds since generation start
  description?: string;   // brief result text
  content?: string;       // accumulated thinking text for this step
}

export interface ChatMessage {
  id: string;
  role: "user" | "ai";
  content: string;
  images?: string[]; // base64 strings
  cards?: Card[];
  steps?: Step[];
  fileCount?: number;
  error?: string;
  summary?: string;  // LLM-generated summary at end of workflow
  timestamp: number;
}
