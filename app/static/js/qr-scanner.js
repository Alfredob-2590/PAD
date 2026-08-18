document.addEventListener("DOMContentLoaded", function () {
    const video        = document.getElementById("qrVideo");
    const canvas       = document.getElementById("qrCanvas");
    const ctx          = canvas.getContext("2d");
    const btnStart     = document.getElementById("btnStartScan");
    const btnStop      = document.getElementById("btnStopScan");
    const scanStatus   = document.getElementById("scanStatus");
    const scanResult   = document.getElementById("scanResult");

    let stream = null;
    let scanning = false;
    let lastScanned = null;
    let lastScannedTime = 0;

    // ---------- Démarrer la caméra ----------
    btnStart.addEventListener("click", async () => {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            alert("Votre navigateur ne supporte pas l'accès à la caméra.");
            return;
        }

        try {
            stream = await navigator.mediaDevices.getUserMedia({
                video: { facingMode: "environment" }, // caméra arrière de préférence
                audio: false
            });

            video.srcObject = stream;
            await video.play();

            btnStart.classList.add("d-none");
            btnStop.classList.remove("d-none");
            scanStatus.textContent = "Recherche d'un QR code...";
            scanning = true;
            requestAnimationFrame(tick);

            // Demander la position GPS une fois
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
    btnStop.addEventListener("click", stopCamera);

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
    function tick() {
        if (!scanning) return;

        if (video.readyState === video.HAVE_ENOUGH_DATA) {
            canvas.height = video.videoHeight;
            canvas.width  = video.videoWidth;
            ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

            const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
            const code = jsQR(imageData.data, imageData.width, imageData.height, {
                inversionAttempts: "dontInvert"
            });

            if (code && code.data) {
                const now = Date.now();
                // Éviter les scans multiples trop rapides (2 secondes)
                if (code.data !== lastScanned || now - lastScannedTime > 2000) {
                    lastScanned = code.data;
                    lastScannedTime = now;
                    processQR(code.data);
                }
            }
        }
        requestAnimationFrame(tick);
    }

    // ---------- Envoi au serveur ----------
    async function processQR(qrData) {
        scanStatus.textContent = "QR détecté – envoi en cours...";

        const type = document.querySelector('input[name="type_pointage"]:checked').value;

        try {
            const response = await fetch("/pointage/scan/process", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    qr: qrData,
                    type: type,
                    lat: window.currentLat || null,
                    lng: window.currentLng || null
                })
            });

            const result = await response.json();

            if (result.success) {
                showResult(true, result.message);
                scanStatus.textContent = "Pointage enregistré !";
                // Petite pause avant de continuer à scanner
                setTimeout(() => {
                    scanStatus.textContent = "Recherche d'un QR code...";
                }, 2500);
            } else {
                showResult(false, result.error || "Erreur inconnue");
                scanStatus.textContent = "Erreur – réessayez";
            }
        } catch (err) {
            console.error(err);
            showResult(false, "Erreur de communication avec le serveur");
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