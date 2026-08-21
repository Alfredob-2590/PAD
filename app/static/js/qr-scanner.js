document.addEventListener("DOMContentLoaded", function () {
    const video      = document.getElementById("qrVideo");
    const canvas     = document.getElementById("qrCanvas");
    const ctx        = canvas.getContext("2d");
    const btnStart   = document.getElementById("btnStartScan");
    const btnStop    = document.getElementById("btnStopScan");
    const scanStatus = document.getElementById("scanStatus");
    const scanResult = document.getElementById("scanResult");

    let stream = null;
    let scanning = false;
    let lastScanned = null;
    let lastScannedTime = 0;
    let isFrozen = false;

    // ---------- Son de déclenchement ----------
    function playShutterSound() {
        const audio = new Audio("https://cdn.pixabay.com/download/audio/2022/03/24/audio_5b09c013b8.mp3?filename=camera-shutter-click-113023.mp3");
        audio.volume = 0.7;
        audio.play().catch(() => {
            // Fallback bip si le son distant échoue
            playBeep();
        });
    }

    function playBeep() {
        try {
            const ctxAudio = new (window.AudioContext || window.webkitAudioContext)();
            const oscillator = ctxAudio.createOscillator();
            const gain = ctxAudio.createGain();
            oscillator.connect(gain);
            gain.connect(ctxAudio.destination);
            oscillator.type = "sine";
            oscillator.frequency.value = 800;
            gain.gain.setValueAtTime(0.3, ctxAudio.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.01, ctxAudio.currentTime + 0.15);
            oscillator.start();
            oscillator.stop(ctxAudio.currentTime + 0.15);
        } catch (e) {
            console.warn("Impossible de jouer le son");
        }
    }

    // ---------- Figer l'image ----------
    function freezeFrame() {
        if (isFrozen) return;
        isFrozen = true;

        canvas.width = video.videoWidth || 640;
        canvas.height = video.videoHeight || 480;
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

        video.classList.add("d-none");
        canvas.classList.remove("d-none");
        canvas.style.width = "100%";
        canvas.style.height = "100%";
        canvas.style.objectFit = "cover";

        if (stream) {
            stream.getTracks().forEach(track => track.stop());
            stream = null;
        }
        scanning = false;

        btnStart.classList.add("d-none");
        btnStop.classList.add("d-none");

        // Bouton "Scanner à nouveau"
        let btnRescan = document.getElementById("btnRescan");
        if (!btnRescan) {
            btnRescan = document.createElement("button");
            btnRescan.id = "btnRescan";
            btnRescan.className = "btn btn-pad-primary btn-lg px-5 mt-3";
            btnRescan.innerHTML = '<i class="bi bi-arrow-repeat me-2"></i>Scanner un autre badge';
            btnRescan.onclick = resetScanner;
            document.querySelector(".card-body").appendChild(btnRescan);
        }
        btnRescan.classList.remove("d-none");
    }

    // ---------- Reprendre le scan ----------
    function resetScanner() {
        isFrozen = false;
        lastScanned = null;
        lastScannedTime = 0;

        canvas.classList.add("d-none");
        video.classList.remove("d-none");

        const btnRescan = document.getElementById("btnRescan");
        if (btnRescan) btnRescan.classList.add("d-none");

        btnStart.classList.remove("d-none");
        scanStatus.textContent = "Cliquez sur « Activer la caméra »";
        scanResult.classList.add("d-none");
    }

    // ---------- Démarrer la caméra ----------
    btnStart.addEventListener("click", async () => {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            alert("Votre navigateur ne supporte pas l'accès à la caméra.");
            return;
        }

        try {
            stream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: "environment" },
                audio: false
            });

            video.srcObject = stream;
            await video.play();
            // Juste après : await video.play();

// Améliorer la netteté et la luminosité côté navigateur (si supporté)
const track = stream.getVideoTracks()[0];
if (track && track.getCapabilities) {
    const capabilities = track.getCapabilities();
    const settings = {};

    if (capabilities.focusMode) {
        settings.focusMode = "continuous";
    }
    if (capabilities.exposureMode) {
        settings.exposureMode = "continuous";
    }
    if (capabilities.whiteBalanceMode) {
        settings.whiteBalanceMode = "continuous";
    }

    track.applyConstraints({ advanced: [settings] }).catch(() => {});
}

            btnStart.classList.add("d-none");
            btnStop.classList.remove("d-none");
            scanStatus.textContent = "Recherche d'un QR code...";
            scanning = true;
            isFrozen = false;
            requestAnimationFrame(tick);

            // GPS
            if (navigator.geolocation) {
                navigator.geolocation.getCurrentPosition(
                    pos => {
                        window.currentLat = pos.coords.latitude;
                        window.currentLng = pos.coords.longitude;
                    },
                    err => console.warn("GPS non disponible", err),
                    { enableHighAccuracy: true, timeout: 8000 }
                );
            }

        } catch (err) {
            console.error(err);
            alert("Impossible d'accéder à la caméra. Vérifiez les permissions.");
        }
    });

    // ---------- Arrêter ----------
    btnStop.addEventListener("click", () => {
        stopCamera();
    });

    function stopCamera() {
        scanning = false;
        if (stream) {
            stream.getTracks().forEach(t => t.stop());
            stream = null;
        }
        video.srcObject = null;
        btnStart.classList.remove("d-none");
        btnStop.classList.add("d-none");
        scanStatus.textContent = "Caméra arrêtée";
    }

    // ---------- Boucle de scan ----------
    // ---------- Boucle de scan optimisée (plus sensible et plus rapide) ----------
    function tick() {
        if (!scanning || isFrozen) return;

        if (video.readyState === video.HAVE_ENOUGH_DATA) {
            // On réduit la résolution pour aller beaucoup plus vite
            const scale = 0.6; // 60% de la taille originale (très bon compromis)
            const w = Math.floor(video.videoWidth * scale);
            const h = Math.floor(video.videoHeight * scale);

            canvas.width = w;
            canvas.height = h;
            ctx.drawImage(video, 0, 0, w, h);

            const imageData = ctx.getImageData(0, 0, w, h);

            // Paramètres plus agressifs de jsQR
            const code = jsQR(imageData.data, imageData.width, imageData.height, {
                inversionAttempts: "attemptBoth",   // essaie normal + inversé
                // plus de tentatives = plus sensible
            });

            if (code && code.data) {
                const now = Date.now();
                // On réduit le délai anti-doublon de 2500ms → 1200ms
                if (code.data !== lastScanned || now - lastScannedTime > 1200) {
                    lastScanned = code.data;
                    lastScannedTime = now;
                    processQR(code.data);
                }
            }
        }
        requestAnimationFrame(tick);
    }

    // ---------- Traitement du QR ----------
    async function processQR(qrData) {
        if (isFrozen) return;

        scanStatus.textContent = "QR détecté – envoi en cours...";
        console.log("QR scanné :", qrData);

        const type = document.querySelector('input[name="type_pointage"]:checked')?.value || "arrivee";

        try {
            const response = await fetch("/pointage/scan/process", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                },
                credentials: "same-origin",
                body: JSON.stringify({
                    qr: qrData,
                    type: type,
                    lat: window.currentLat || null,
                    lng: window.currentLng || null
                })
            });

            const text = await response.text();
            let result;
            try {
                result = JSON.parse(text);
            } catch (e) {
                showResult(false, "Le serveur a renvoyé une erreur. Voir console.");
                return;
            }

            if (result.success) {
                // ===== SUCCÈS =====
                playShutterSound();   // Son
                freezeFrame();        // Image figée

                showResult(true, result.message);
                scanStatus.textContent = "✓ Pointage enregistré";
            } else {
                showResult(false, result.error || "Erreur inconnue");
                scanStatus.textContent = "Erreur – réessayez";
            }

        } catch (err) {
            console.error("Erreur fetch :", err);
            showResult(false, "Erreur réseau : " + err.message);
            scanStatus.textContent = "Erreur réseau";
        }
    }

    function showResult(success, message) {
        scanResult.classList.remove("d-none", "alert-success", "alert-danger");
        scanResult.classList.add(success ? "alert-success" : "alert-danger");
        scanResult.innerHTML = `<strong>${success ? "Succès" : "Erreur"}</strong> — ${message}`;
    }

    // Arrêt propre
    window.addEventListener("beforeunload", stopCamera);
});