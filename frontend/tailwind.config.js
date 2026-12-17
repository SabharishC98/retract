/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        mist: "#dde3e8",
        aubergine: "#3a0f34",
        marigold: "#eaaa00",
      },
    },
  },
  plugins: [],
};
