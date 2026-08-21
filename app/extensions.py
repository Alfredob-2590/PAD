from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask import jsonify, request

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"

# ----- Gestion spéciale pour les appels AJAX -----
@login_manager.unauthorized_handler
def unauthorized():
    # Si c'est une requête AJAX / JSON → on renvoie du JSON au lieu de rediriger
    if request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest" or \
       request.path.startswith("/pointage/scan/process"):
        return jsonify({
            "success": False,
            "error": "Session expirée. Veuillez vous reconnecter."
        }), 401
    # Sinon comportement normal (redirection vers login)
    from flask import redirect, url_for
    return redirect(url_for("auth.login"))