// Enregistrement du Service Worker
if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
        navigator.serviceWorker.register("/static/sw.js")
            .then(reg => console.log("Service Worker enregistré", reg.scope))
            .catch(err => console.log("Erreur SW:", err));
    });
}