import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Vibe Code — AI App Generator",
  description: "Describe your app idea and watch it come to life",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-[#0f0f19] text-gray-100 min-h-screen antialiased">
        {children}
      </body>
    </html>
  );
}
