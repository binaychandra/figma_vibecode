"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight, ArrowUpRight, BookOpen, CodeXml, FilePlus2, LoaderCircle,
  MonitorPlay, Paperclip, PencilRuler, Shuffle, X,
} from "lucide-react";
import { Attachment, readImages } from "@/components/Attachments";
import { Brand, ThemeSwitch } from "@/components/Brand";
import "./home.css";

const examples = [
  ["dashboard", "Finance dashboard", "Create a personal finance dashboard with a balance chart, monthly income and spending, and a searchable list of transactions. Use lavender accents."],
  ["portfolio", "Portfolio site", "Build a photography portfolio with a full-width mountain landscape, bold editorial typography, a project gallery and a contact page."],
  ["tasks", "Task manager", "Build a task manager with a mint green Kanban board, draggable cards, priority labels, due dates and assignees."],
  ["music", "Music player", "Design a compact music player with album art, a seek bar, playback controls and a queue. Let me play local audio files."],
  ["pdf", "PDF viewer", "Create a PDF viewer with drag and drop upload, page thumbnails, zoom controls and text search."],
  ["confetti", "Confetti animation", "Build an interactive confetti animation with adjustable colors, gravity and burst size. Let me trigger a burst by clicking anywhere."],
  ["calculator", "Calculator", "Make a calculator with a number pad, keyboard support, percentages and a history of calculations."],
  ["game", "Tic-tac-toe", "Build a two-player tic-tac-toe game with a scoreboard, winning line animation and a replay button."],
];

function HowItWorks() {
  const dialog = useRef<HTMLDialogElement>(null);
  return (
    <>
      <button className="help-button" onClick={() => dialog.current?.showModal()}>
        <BookOpen size={18} aria-hidden /> How it works
      </button>
      <dialog ref={dialog} className="guide" aria-labelledby="guide-title" onClick={e => {
        if (e.target === e.currentTarget) dialog.current?.close();
      }}>
        <div>
          <div className="row">
            <h2 id="guide-title">How it works</h2>
            <button className="icon-button" aria-label="Close guide" onClick={() => dialog.current?.close()}><X size={20} /></button>
          </div>
          <ol>
            <li><PencilRuler aria-hidden /><div><h3>Describe your app</h3>Start with an example or write your own brief. Attach a screenshot or import a Figma design. Add a requirements document with your Figma link for a full-stack build.</div></li>
            <li><CodeXml aria-hidden /><div><h3>Follow the build</h3>Choose Generate to open the workspace. Expand a step in the timeline to see what FigmaFlow analyzed or built.</div></li>
            <li><MonitorPlay aria-hidden /><div><h3>Preview and refine</h3>Try the app in Preview, request changes in chat and inspect the files. Download the code before leaving the session.</div></li>
          </ol>
          <button className="primary" onClick={() => dialog.current?.close()}>Got it</button>
        </div>
      </dialog>
    </>
  );
}

export default function HomePage() {
  const router = useRouter();
  const [prompt, setPrompt] = useState("");
  const [figmaUrl, setFigmaUrl] = useState("");
  const [showFigma, setShowFigma] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [images, setImages] = useState<File[]>([]);
  const [prd, setPrd] = useState<File | null>(null);
  const [start, setStart] = useState(0);
  const fileInput = useRef<HTMLInputElement>(null);
  const prdInput = useRef<HTMLInputElement>(null);
  const promptInput = useRef<HTMLTextAreaElement>(null);

  async function generate() {
    if (loading || !prompt.trim()) return;
    const url = figmaUrl.trim();
    if ((url || prd) && !/^https:\/\/(www\.)?figma\.com\/(design|file)\/[a-z0-9]+/i.test(url)) {
      setError("Enter a Figma design or file link starting with https://www.figma.com/design/ or /file/.");
      return;
    }

    setLoading(true);
    setError("");
    try {
      const encoded = await readImages(images);
      const response = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: prompt.trim(),
          figma_url: url || null,
          images: encoded.length ? encoded : null,
          prd_content: prd ? await prd.text() : null,
        }),
      });
      if (!response.ok) throw new Error("Couldn’t start the build. Check the server connection and try again.");
      const { session_id } = await response.json();
      // A large image can exceed browser storage even when the build started successfully.
      try {
        sessionStorage.setItem(`session_${session_id}`, JSON.stringify({ prompt, images: encoded }));
      } catch {
        try { sessionStorage.setItem(`session_${session_id}`, JSON.stringify({ prompt })); } catch {}
      }
      router.push(`/workspace/?sessionId=${encodeURIComponent(session_id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn’t start the build. Please try again.");
      setLoading(false);
    }
  }

  return (
    <div className="home">
      <header className="home-header row">
        <Brand />
        <nav aria-label="Help and appearance"><HowItWorks /><ThemeSwitch /></nav>
      </header>
      <main className="builder">
        <div className="intro">
          <img src="/flow.svg" width="202" height="72" alt="" />
          <h1>What will you <em>build?</em></h1>
          <p>Turn an idea, screenshot or Figma design into a working web app.</p>
        </div>
        <form onSubmit={e => { e.preventDefault(); generate(); }} noValidate>
          <fieldset className="composer" disabled={loading}>
            <label className="sr-only" htmlFor="prompt">Describe your app</label>
            <textarea
              id="prompt" ref={promptInput} value={prompt} maxLength={10000}
              placeholder="Describe the app you want to build…" rows={3}
              onChange={e => { setPrompt(e.target.value); setError(""); }}
              onKeyDown={e => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && !matchMedia("(pointer: coarse)").matches) {
                  e.preventDefault();
                  generate();
                }
              }}
            />
            <input type="file" ref={fileInput} accept="image/*" multiple hidden onChange={e => {
              setImages([...images, ...Array.from(e.target.files || [])]);
              e.target.value = "";
            }} />
            {images.length > 0 && <div className="attachments">
              {images.map((file, i) => <Attachment key={i} file={file} disabled={loading} remove={() => setImages(images.filter((_, j) => j !== i))} />)}
            </div>}
            {showFigma && (
              <div className="import-fields" id="figma-fields">
                <input type="url" aria-label="Figma design URL" autoFocus placeholder="Paste your Figma design link" value={figmaUrl}
                  onChange={e => { setFigmaUrl(e.target.value); setError(""); }} />
                <input type="file" ref={prdInput} accept=".md,.txt" hidden onChange={e => {
                  setPrd(e.target.files?.[0] ?? null);
                  e.target.value = "";
                }} />
                {prd ? <Attachment file={prd} remove={() => setPrd(null)} disabled={loading} /> :
                  <button type="button" onClick={() => prdInput.current?.click()}><FilePlus2 size={16} aria-hidden /> Add PRD (.md or .txt)</button>}
              </div>
            )}
            <div className="row composer-actions">
              <button type="button" className="tool" title="Attach images" onClick={() => fileInput.current?.click()}>
                <Paperclip size={17} aria-hidden /> Attach
              </button>
              <button type="button" className="tool" aria-expanded={showFigma} aria-controls="figma-fields"
                onClick={() => { setShowFigma(!showFigma); setError(""); if (showFigma) { setFigmaUrl(""); setPrd(null); } }}>
                <svg width="14" height="20" viewBox="0 0 20 30" aria-hidden>
                  <path fill="#f24e1e" d="M10 0H5a5 5 0 0 0 0 10h5Z" />
                  <path fill="#ff7262" d="M10 0h5a5 5 0 0 1 0 10h-5Z" />
                  <path fill="#a259ff" d="M10 10H5a5 5 0 0 0 0 10h5Z" />
                  <circle cx="15" cy="15" r="5" fill="#1abcfe"/>
                  <path fill="#0acf83" d="M10 20H5a5 5 0 1 0 5 5Z" />
                </svg>
                {showFigma ? "Remove" : <span><span className="import-verb">Import </span>Figma</span>}
              </button>
              <button type="submit" className="primary" disabled={loading || !prompt.trim()}>
                {loading ? <>Starting <LoaderCircle className="animate-spin" size={18} aria-hidden /></> : <>Generate <ArrowRight size={18} aria-hidden /></>}
              </button>
            </div>
          </fieldset>
          {error && <p role="alert" className="warning">{error}</p>}
        </form>
        <section className="examples" aria-labelledby="example-title">
          <div className="row">
            <h2 id="example-title">Start with an example</h2>
            <button disabled={loading} onClick={() => setStart(start === 0 ? 4 : 0)}><Shuffle size={16} aria-hidden />Shuffle</button>
          </div>
          <div className="example-grid" aria-live="polite">
            {examples.slice(start, start + 4).map(([image, title, text]) => (
              <button key={image} className="example" disabled={loading} onClick={() => {
                setPrompt(text);
                setError("");
                promptInput.current?.focus();
              }}>
                <img src={`/examples/${image}.svg`} alt="" width="240" height="144" />
                <span className="row">{title} <ArrowUpRight size={16} aria-hidden /></span>
              </button>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
