import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

const sans = localFont({
  src: "../../node_modules/@fontsource-variable/dm-sans/files/dm-sans-latin-standard-normal.woff2",
  weight: "100 1000",
  variable: "--font-ui",
});
const display = localFont({
  src: "../../node_modules/@fontsource-variable/fraunces/files/fraunces-latin-standard-italic.woff2",
  weight: "100 900",
  style: "italic",
  variable: "--font-display",
});

export const metadata: Metadata = {
  icons: { icon: "/icon.svg" },
  title: "FigmaFlow — Web app builder",
  description: "Turn an idea, a screenshot or a Figma design into a React app. Preview it, refine it and download the code.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${display.variable}`} suppressHydrationWarning>
      <body>
        <script dangerouslySetInnerHTML={{ __html: `try { if (localStorage.getItem("theme") === "dark") document.documentElement.dataset.theme = "dark" } catch {}` }} />
        {children}
      </body>
    </html>
  );
}
