if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker
      .register("/static/sw.js")
      .then((reg) => console.log("PWA prête", reg.scope))
      .catch((err) => console.log("SW erreur:", err));
  });
}