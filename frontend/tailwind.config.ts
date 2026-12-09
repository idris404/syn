import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        syn: {
          bg: "#f7f9f7",
          surface: "#ffffff",
          border: "#dce6df",
          accent: "#176b5b",
          success: "#18764d",
          warning: "#9a6915",
          danger: "#b83e44",
          text: "#1e3330",
          muted: "#647771",
        },
      },
    },
  },
  plugins: [],
};

export default config;
