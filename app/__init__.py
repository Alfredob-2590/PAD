from flask import Flask
from app.config import Config
from app.extensions import db, migrate, login_manager
from app.models import User
import os

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # Création du dossier uploads
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ---------- Blueprints ----------
    from app.auth.routes import bp as auth_bp
    from app.badges.routes import bp as badges_bp
    from app.pointage.routes import bp as pointage_bp
    from app.main.routes import bp as main_bp   # si vous l'avez encore

    app.register_blueprint(auth_bp)
    app.register_blueprint(badges_bp)
    app.register_blueprint(pointage_bp)
    
    # Si vous avez le blueprint main :
    try:
        app.register_blueprint(main_bp)
    except NameError:
        pass

    # Route d'accueil de secours (si pas de main)
    @app.route("/")
    def index():
        from flask_login import current_user
        from flask import redirect, url_for
        if current_user.is_authenticated:
            return redirect(url_for("badges.library"))
        return redirect(url_for("auth.login"))

    return app