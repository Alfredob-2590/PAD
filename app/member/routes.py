from flask import Blueprint, render_template, redirect, url_for, flash, session, request
from flask_login import login_required, current_user
from app.models import Employee
from app.extensions import db
from datetime import datetime

bp = Blueprint("member", __name__, url_prefix="/membre")


def get_current_employee():
    """Récupère l'employé lié à la session agent"""
    employee_id = session.get("employee_id")
    if not employee_id:
        return None
    return Employee.query.get(employee_id)


@bp.route("/")
@bp.route("/dashboard")
@login_required
def dashboard():
    if current_user.role != "agent":
        return redirect(url_for("admin.dashboard"))

    emp = get_current_employee()
    if not emp:
        flash("Session invalide. Veuillez vous reconnecter.", "warning")
        return redirect(url_for("auth.login"))

    return render_template("member/dashboard.html", employee=emp)


@bp.route("/badge")
@login_required
def badge():
    if current_user.role != "agent":
        return redirect(url_for("admin.dashboard"))

    emp = get_current_employee()
    if not emp:
        flash("Session invalide. Veuillez vous reconnecter.", "warning")
        return redirect(url_for("auth.login"))

    if not emp.qr_payload:
        flash("Vous n'avez pas encore de badge. Veuillez d'abord le créer.", "warning")
        return render_template("member/no_badge.html", employee=emp)

    return render_template("member/badge.html", employee=emp)


@bp.route("/badge/edit", methods=["GET", "POST"])
@login_required
def edit_badge():
    if current_user.role != "agent":
        return redirect(url_for("admin.dashboard"))

    emp = get_current_employee()
    if not emp:
        flash("Session invalide.", "warning")
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        # L'agent peut modifier certains champs (pas le matricule ni l'ID)
        emp.telephone = request.form.get("telephone", "").strip() or None
        emp.fonction = request.form.get("fonction", "").strip() or None

        # Photo (optionnelle)
        photo = request.files.get("photo")
        if photo and photo.filename:
            from werkzeug.utils import secure_filename
            import os
            from flask import current_app
            filename = f"{emp.unique_id}.jpg"
            path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
            photo.save(path)
            emp.photo_path = f"uploads/{filename}"

        db.session.commit()
        flash("Vos informations ont été mises à jour.", "success")
        return redirect(url_for("member.badge"))

    return render_template("member/edit_badge.html", employee=emp)