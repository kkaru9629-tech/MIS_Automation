export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#111827",
        muted: "#6b7280",
        line: "#e5e7eb",
        panel: "#ffffff",
        wash: "#f6f8fb",
        brand: "#0f3d4c",
        teal: "#0f766e",
        amber: "#b7791f",
        danger: "#b91c1c"
      },
      boxShadow: {
        soft: "0 10px 30px rgba(15, 23, 42, 0.06)",
        dashboard: "0 18px 50px rgba(2, 6, 23, 0.18)",
        card: "0 8px 24px rgba(15, 23, 42, 0.06)"
      }
    }
  },
  plugins: []
};
