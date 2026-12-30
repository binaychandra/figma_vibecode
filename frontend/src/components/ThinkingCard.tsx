import type { Card } from "@/types/chat";

export default function ThinkingCard({ card }: { card: Card }) {
  return (
    <>
      <p>{card.summary}</p>
      {card.detail && (
        <details>
          <summary>{card.title} details</summary>
          <pre>{card.detail}</pre>
        </details>
      )}
    </>
  );
}
