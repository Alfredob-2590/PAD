document.addEventListener("DOMContentLoaded", function () {
    const photoInput     = document.getElementById("photoInput");
    const photoPreview   = document.getElementById("photoPreview");
    const cameraPreview  = document.getElementById("cameraPreview");
    const btnCamera      = document.getElementById("btnCamera");
    const btnCapture     = document.getElementById("btnCapture");
    const btnStopCamera  = document.getElementById("btnStopCamera");
    const photoBase64    = document.getElementById("photoBase64");
    const cameraStatus   = document.getElementById("cameraStatus");

    let stream = null;

    // ---------- Prévisualisation d'un fichier sélectionné ----------
    if (photoInput) {
        photoInput.addEventListener("change", function (e) {
            const file = e.target.files[0];
            if (!file) return;

            const reader = new FileReader();
            reader.onload = function (ev) {
                photoPreview.src = ev.target.result;
                photoPreview.classList.remove("d-none");
                cameraPreview.classList.add("d-none");
                if (photoBase64) photoBase64.value = "";
                stopCamera();
            };
            reader.readAsDataURL(file);
        });
    }

    // ---------- Activer la caméra ----------
    if (btnCamera) {
        btnCamera.addEventListener("click", async function () {
            // Vérifier si le navigateur supporte getUserMedia
            if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
                alert("Votre navigateur ne supporte pas l'accès à la caméra.\nUtilisez Chrome, Firefox ou Edge récent.");
                return;
            }

            try {
                // Contraintes plus permissives (meilleure compatibilité)
                const constraints = {
                    video: {
                        facingMode: "user",          // caméra avant
                        width:  { ideal: 640 },
                        height: { ideal: 480 }
                    },
                    audio: false
                };

                stream = await navigator.mediaDevices.getUserMedia(constraints);

                cameraPreview.srcObject = stream;
                cameraPreview.classList.remove("d-none");
                photoPreview.classList.add("d-none");

                btnCamera.classList.add("d-none");
                btnCapture.classList.remove("d-none");
                btnStopCamera.classList.remove("d-none");

                if (cameraStatus) {
                    cameraStatus.textContent = "Caméra active – positionnez-vous et cliquez sur « Prendre la photo »";
                    cameraStatus.classList.remove("text-danger");
                    cameraStatus.classList.add("text-success");
                }

            } catch (err) {
                console.error("Erreur caméra :", err);

                let message = "Impossible d'accéder à la caméra.\n\n";

                if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
                    message += "Vous avez refusé l'autorisation.\nAutorisez la caméra dans les paramètres du navigateur et rechargez la page.";
                } else if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
                    message += "Aucune caméra détectée sur cet appareil.";
                } else if (err.name === "NotReadableError" || err.name === "TrackStartError") {
                    message += "La caméra est déjà utilisée par une autre application.";
                } else {
                    message += "Erreur : " + err.message;
                }

                alert(message);

                if (cameraStatus) {
                    cameraStatus.textContent = "Erreur d'accès à la caméra";
                    cameraStatus.classList.add("text-danger");
                }
            }
        });
    }

    // ---------- Capturer la photo ----------
    if (btnCapture) {
        btnCapture.addEventListener("click", function () {
            if (!stream) return;

            const canvas = document.createElement("canvas");
            canvas.width  = cameraPreview.videoWidth  || 640;
            canvas.height = cameraPreview.videoHeight || 480;

            const ctx = canvas.getContext("2d");
            // Miroir horizontal (effet selfie naturel)
            ctx.translate(canvas.width, 0);
            ctx.scale(-1, 1);
            ctx.drawImage(cameraPreview, 0, 0, canvas.width, canvas.height);

            const dataUrl = canvas.toDataURL("image/jpeg", 0.85);

            photoPreview.src = dataUrl;
            photoPreview.classList.remove("d-none");
            cameraPreview.classList.add("d-none");

            if (photoBase64) {
                photoBase64.value = dataUrl;
            }

            // On vide l'input file pour éviter les conflits
            if (photoInput) photoInput.value = "";

            stopCamera();

            if (cameraStatus) {
                cameraStatus.textContent = "Photo capturée avec succès";
                cameraStatus.classList.remove("text-danger");
                cameraStatus.classList.add("text-success");
            }
        });
    }

    // ---------- Arrêter la caméra ----------
    if (btnStopCamera) {
        btnStopCamera.addEventListener("click", function () {
            stopCamera();
            photoPreview.classList.remove("d-none");
            if (cameraStatus) {
                cameraStatus.textContent = "Caméra arrêtée";
                cameraStatus.classList.remove("text-success", "text-danger");
            }
        });
    }

    function stopCamera() {
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
            stream = null;
        }
        if (cameraPreview) {
            cameraPreview.srcObject = null;
            cameraPreview.classList.add("d-none");
        }
        if (btnCamera)     btnCamera.classList.remove("d-none");
        if (btnCapture)    btnCapture.classList.add("d-none");
        if (btnStopCamera) btnStopCamera.classList.add("d-none");
    }

    // Arrêter la caméra si on quitte la page
    window.addEventListener("beforeunload", stopCamera);
});