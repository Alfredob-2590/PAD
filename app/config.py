import os
from datetime import time
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-key-change-me-pad-2026"
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or "sqlite:///pad.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 Mo
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # À l'intérieur de la classe Config
    MANAGER_EMAILS = [
    "contact.jeproduction@gmail.com",
    "ecobusiness.production@gmail.com"
    # ajoutez d'autres emails si besoin
    ]

    # ========== HORAIRES DE TRAVAIL ==========
    WORK_START = time(7, 30)      # 07h30
    WORK_END   = time(15, 30)     # 15h30
    PAUSE_START = time(12, 0)     # 12h00
    PAUSE_END   = time(13, 0)     # 13h00
    PAUSE_MAX_MINUTES = 30