/** Masar design tokens (docs/03-design/architecture-design.md §9.1). */
const defaultTheme = require("tailwindcss/defaultTheme");

module.exports = {
  content: ["./templates/**/*.html", "./static/js/**/*.js", "./masar/**/*.py", "./masar/**/templates/**/*.html"],
  theme: {
    extend: {
      colors: {
        primary: {
          50: "#EEF7F8",
          100: "#D5ECEF",
          200: "#ABD8DF",
          300: "#77BDC8",
          400: "#3F98A7",
          500: "#1D7B8C",
          600: "#136A7B",
          700: "#0E5E6F",
          800: "#0B4A58",
          900: "#083843",
        },
        accent: { DEFAULT: "#C8963E", light: "#F3E6CC", dark: "#9C7128" },
        surface: "#F6F8F9",
        success: { DEFAULT: "#15803D", light: "#DCFCE7" },
        warning: { DEFAULT: "#B45309", light: "#FEF3C7" },
        danger: { DEFAULT: "#B42318", light: "#FEE4E2" },
        info: { DEFAULT: "#1D4ED8", light: "#DBEAFE" },
        criticality: {
          critical: "#B42318",
          high: "#E8590C",
          medium: "#CA8A04",
          low: "#15803D",
          none: "#64748B",
          unclassified: "#94A3B8",
        },
      },
      fontFamily: {
        arabic: ["Cairo", ...defaultTheme.fontFamily.sans],
        latin: ["Inter", "Cairo", ...defaultTheme.fontFamily.sans],
      },
    },
  },
  plugins: [require("@tailwindcss/forms")],
};
