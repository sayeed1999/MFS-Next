/** @type {import('tailwindcss').Config} */
// Design tokens from design/styles.css and the design/app/*.html Tailwind config (same as web/src/app/globals.css).
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./src/**/*.{ts,tsx}"],
  presets: [require("nativewind/preset")],
  theme: {
    extend: {
      colors: {
        bk: {
          50: "#FFF0F6",
          100: "#FFD9E8",
          200: "#FFB3D1",
          400: "#F2559A",
          500: "#E2136E",
          600: "#C70F60",
          700: "#9E0B4C",
          900: "#4A0624",
        },
        accent: "#8B5CF6",
        surface: "#FBF6F9",
        ink: "#1E293B",
        frame: "#DDE1E8",
        scrim: "#1A0410",
        "header-end": "#6E0839",
      },
      borderRadius: {
        dialog: "28px",
        phone: "36px",
      },
      fontFamily: {
        sans: ["System"],
      },
    },
  },
  plugins: [],
};
