/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        obsidian: {
          50: "#f4f3f8",
          100: "#e9e7f1",
          200: "#d3cfe3",
          300: "#b6aecf",
          400: "#9488b7",
          500: "#7a6aa0",
          600: "#655486",
          700: "#54446d",
          800: "#473b5b",
          900: "#3d344d",
          950: "#231e2e",
        },
      },
    },
  },
  plugins: [],
};
