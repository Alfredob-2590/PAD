from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from io import BytesIO
from PIL import Image
import os

def generate_badge_pdf(employee, photo_full_path: str = None, qr_buffer: BytesIO = None):
    """
    Génère un badge format carte de crédit (85.6 × 54 mm)
    """
    width, height = 85.6 * mm, 54 * mm
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=(width, height))

    # Fond bleu PAD
    c.setFillColorRGB(0.161, 0.227, 0.541)  # #293A8A
    c.rect(0, 0, width, height, fill=1, stroke=0)

    # Zone blanche
    c.setFillColorRGB(1, 1, 1)
    c.roundRect(2.5*mm, 2.5*mm, width - 5*mm, height - 5*mm, 2.5*mm, fill=1, stroke=0)

    # Photo
    if photo_full_path and os.path.exists(photo_full_path):
        try:
            c.drawImage(
                photo_full_path,
                4*mm, height - 30*mm,
                width=22*mm, height=22*mm,
                preserveAspectRatio=True, mask="auto"
            )
        except Exception:
            pass

    # Texte
    c.setFillColorRGB(0.161, 0.227, 0.541)
    c.setFont("Helvetica-Bold", 9)
    full_name = f"{employee.prenom} {employee.nom}"
    c.drawString(29*mm, height - 11*mm, full_name[:28])

    c.setFont("Helvetica", 7)
    c.drawString(29*mm, height - 16*mm, (employee.fonction or "")[:32])
    c.drawString(29*mm, height - 20.5*mm, employee.service[:32])
    c.drawString(29*mm, height - 25*mm, f"Mat. : {employee.matricule}")

    # QR Code
    if qr_buffer:
        qr_buffer.seek(0)
        qr_img = ImageReader(qr_buffer)
        c.drawImage(qr_img, width - 27*mm, 6*mm, width=21*mm, height=21*mm)

    # Footer
    c.setFont("Helvetica", 5)
    c.setFillColorRGB(0.4, 0.4, 0.4)
    date_str = employee.created_at.strftime("%d/%m/%Y à %H:%M")
    c.drawCentredString(width / 2, 3.2*mm, f"Badge généré le {date_str}")

    c.save()
    buffer.seek(0)
    return buffer