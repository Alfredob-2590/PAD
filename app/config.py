import os
from dotenv import load_dotenv
from datetime import time

# Horaires de travail
WORK_START = time(7, 30)
WORK_END   = time(15, 30)
PAUSE_START = time(12, 0)
PAUSE_END   = time(13, 0)
PAUSE_MAX_MINUTES = 30

load_dotenv()

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-key-change-me"
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or "sqlite:///pad.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 Mo
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}