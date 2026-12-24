import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        // Token Warna Resmi dari logo.png
        pulih: {
          bg: "#0E152D",          // Deep Midnight Navy (Background Utama)
          surface: "#16203B",     // Card Surface / Container Panel
          border: "#233154",      // Border & Line Divider
          blue: "#37A1D9",        // Primary AI Blue (Perisai Agent Engine)
          blueHover: "#2B8FC6",
          green: "#30A479",       // Primary Brand Green (HITL Checkmark & Text PULIH)
          greenHover: "#268C66",
          text: "#F8FAFC",        // Slate 50 (Teks Utama)
          muted: "#94A3B8",       // Slate 400 (Teks Sekunder)
        },
        // Indikator Warna Risiko Transparan (Anti-AI Slop)
        risk: {
          low: "#30A479",         // Emerald Mint (Risiko Rendah / Safe)
          lowBg: "rgba(48, 164, 121, 0.12)",
          medium: "#F59E0B",      // Amber Gold (Risiko Sedang / Waspada)
          mediumBg: "rgba(245, 158, 11, 0.12)",
          high: "#F43F5E",        // Crimson Rose (Risiko Tinggi / Scam)
          highBg: "rgba(244, 63, 94, 0.15)",
          unknown: "#64748B",     // Slate Gray (Belum Ditentukan)
          unknownBg: "rgba(100, 116, 139, 0.12)",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "Plus Jakarta Sans", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      boxShadow: {
        "pulih-glow": "0 0 20px -5px rgba(55, 161, 217, 0.3)",
        "hitl-glow": "0 0 25px -5px rgba(48, 164, 121, 0.4)",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;