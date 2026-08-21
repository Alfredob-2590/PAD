from io import BytesIO
from PIL import Image
import os


def make_faded_logo(logo_path, max_size=(500, 500), opacity=40):
    """
    Prépare le logo en semi-transparence pour filigrane PDF.
    opacity : 0 (invisible) à 255 (opaque). 35–50 = fondu discret.
    """
    if not logo_path or not os.path.exists(logo_path):
        return None

    img = Image.open(logo_path).convert("RGBA")

    # Redimensionner en gardant les proportions
    img.thumbnail(max_size, Image.LANCZOS)

    # Appliquer la transparence
    r, g, b, a = img.split()
    a = a.point(lambda p: min(p, opacity) if p > 0 else 0)
    img = Image.merge("RGBA", (r, g, b, a))

    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer