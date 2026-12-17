/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        sand: "#e8e0d2",
        gold: "#b89a5a",
        navy: "#0e1d61",
      },
    },
  },
  plugins: [],
};
