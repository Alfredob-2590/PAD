import qrcode
from io import BytesIO
from PIL import Image

def generate_qr_payload(unique_id: str, service: str) -> str:
    """Génère le payload : PAD-{unique_id}-{3 premières lettres du service}"""
    prefix = (service[:3] if service else "GEN").upper()
    return f"PAD-{unique_id}-{prefix}"

def create_qr_image(payload: str, size: int = 280) -> BytesIO:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#293A8A", back_color="white")
    img = img.resize((size, size), Image.LANCZOS)

    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer