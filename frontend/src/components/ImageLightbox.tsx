"use client";

import { useEffect, useRef } from "react";
import { X } from "lucide-react";

export default function ImageLightbox({ src, onClose }: { src: string; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return (
    <dialog className="rounded-xl" ref={dialog} aria-label="Attached image" onClose={onClose}
      onClick={e => { if (e.target === e.currentTarget) dialog.current?.close(); }}>
      <button className="icon-button ml-auto" aria-label="Close image" onClick={() => dialog.current?.close()}>
        <X size={20} aria-hidden />
      </button>
      <img src={src} alt="Full size attachment" className="max-w-[90vw] max-h-[80dvh] object-contain" />
    </dialog>
  );
}
