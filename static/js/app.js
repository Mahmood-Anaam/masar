// Masar UI behaviour. Uses the Alpine.js CSP build: components are registered here,
// templates only reference them by name (no inline JavaScript; see CSP in settings).
document.addEventListener("alpine:init", () => {
  window.Alpine.data("shell", () => ({
    open: false,
    toggle() { this.open = !this.open; },
    close() { this.open = false; },
    get sidebarClass() { return this.open ? "!translate-x-0" : ""; },
  }));
  window.Alpine.data("dropdown", () => ({
    open: false,
    toggle() { this.open = !this.open; },
    close() { this.open = false; },
  }));
});
