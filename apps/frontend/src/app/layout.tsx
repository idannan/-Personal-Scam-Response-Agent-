import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import "./globals.css";

const inter = localFont({
  src: "./fonts/GeistVF.woff",
  variable: "--font-inter",
  weight: "100 900",
});

const mono = localFont({
  src: "./fonts/GeistMonoVF.woff",
  variable: "--font-mono",
  weight: "100 900",
});

export const metadata: Metadata = {
  title: "PULIH — Agentic Digital Incident Response Platform",
  description:
    "Investigasi insiden digital transparan dengan Multi-Agent AI dan Human-in-the-Loop Approval.",
  applicationName: "PULIH",
  manifest: "/manifest.webmanifest",
};

export const viewport: Viewport = {
  themeColor: "#0E152D",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>): React.JSX.Element {
  return (
    <html lang="id" className="dark">
      <body className={`${inter.variable} ${mono.variable} font-sans antialiased bg-pulih-bg text-pulih-text`}>
        {children}
      </body>
    </html>
  );
}
