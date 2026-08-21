from flask import Flask, redirect, url_for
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

    # Dossier uploads
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ========== BLUEPRINTS ==========
    from app.auth.routes import bp as auth_bp
    from app.badges.routes import bp as badges_bp
    from app.pointage.routes import bp as pointage_bp
    from app.agenda.routes import bp as agenda_bp
    from app.reports.routes import bp as reports_bp
    from app.member.routes import bp as member_bp
    from app.admin.routes import bp as admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(badges_bp)
    app.register_blueprint(pointage_bp)
    app.register_blueprint(agenda_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(member_bp)
    app.register_blueprint(admin_bp)

    # ========== Route d'accueil ==========
    @app.route("/")
    def index():
        return redirect(url_for("pointage.scan"))

    return app