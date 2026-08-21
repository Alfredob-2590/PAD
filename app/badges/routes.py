import os
import uuid
import base64
from datetime import datetime
from io import BytesIO

from flask import (
    Blueprint, render_template, request, flash, redirect,
    url_for, current_app, send_file, abort
)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models import Employee
from app.utils.qr import generate_qr_payload, create_qr_image
from app.utils.pdf_badge import generate_badge_pdf
from app.extensions import db
from app.models import Employee

bp = Blueprint("badges", __name__, url_prefix="/badges")

def allowed_file(filename):
    return "." in filename and \
           filename.rsplit(".", 1)[1].lower() in current_app.config["ALLOWED_EXTENSIONS"]

def save_photo(file_storage=None, base64_data=None, unique_id=None):
    """Sauvegarde une photo (fichier ou base64) et retourne le chemin relatif"""
    upload_folder = current_app.config["UPLOAD_FOLDER"]
    filename = f"{unique_id}.jpg"
    full_path = os.path.join(upload_folder, filename)

    if base64_data and base64_data.startswith("data:image"):
        # Photo prise par la caméra
        header, encoded = base64_data.split(",", 1)
        data = base64.b64decode(encoded)
        with open(full_path, "wb") as f:
            f.write(data)
        return f"uploads/{filename}"

    if file_storage and file_storage.filename and allowed_file(file_storage.filename):
        file_storage.save(full_path)
        return f"uploads/{filename}"

    return None

@bp.route("/")
@login_required
def library():
    employees = Employee.query.filter_by(is_active=True).order_by(Employee.nom, Employee.prenom).all()
    return render_template("badges/library.html", employees=employees)

@bp.route("/create", methods=["GET", "POST"])
def create():
    if request.method == "POST":
        nom = request.form.get("nom", "").strip().upper()
        prenom = request.form.get("prenom", "").strip().title()
        fonction = request.form.get("fonction", "").strip() or None
        service = request.form.get("service", "").strip()
        matricule = request.form.get("matricule", "").strip()
        telephone = request.form.get("telephone", "").strip() or None

        if not all([nom, prenom, service, matricule]):
            flash("Les champs Nom, Prénom, Service et Matricule sont obligatoires.", "danger")
            return redirect(url_for("badges.create"))

        # ===== Vérification : l'agent doit figurer dans « Agents en poste » =====
        agent = Employee.query.filter(
            db.func.upper(Employee.nom) == nom,
            db.func.lower(Employee.prenom) == prenom.lower(),
            Employee.is_active == True
        ).first()

        # Contrôle plus strict avec le matricule si fourni
        if not agent:
            agent = Employee.query.filter(
                Employee.matricule == matricule,
                Employee.is_active == True
            ).first()

        if not agent:
            flash(
                "Votre nom ne figure pas dans la liste des agents en poste. "
                "Vous ne pouvez pas créer un badge. "
                "Veuillez contacter l'administration.",
                "danger"
            )
            return redirect(url_for("badges.create"))

        # Vérifier que le matricule correspond bien
        if agent.matricule != matricule:
            flash(
                "Le matricule saisi ne correspond pas à l'agent enregistré en poste. "
                "Vous ne pouvez pas créer un badge.",
                "danger"
            )
            return redirect(url_for("badges.create"))

        # Si le badge existe déjà
        if agent.qr_payload:
            flash(
                f"Un badge existe déjà pour {agent.prenom} {agent.nom}. "
                "Vous pouvez le télécharger depuis votre espace membre.",
                "warning"
            )
            return redirect(url_for("badges.create"))

        # ===== Création / finalisation du badge pour l'agent existant =====
        from app.utils.qr import generate_qr_payload
        import os
        import base64
        from flask import current_app

        # Photo
        photo_file = request.files.get("photo")
        photo_base64 = request.form.get("photo_base64")
        photo_rel_path = None

        upload_folder = current_app.config["UPLOAD_FOLDER"]
        filename = f"{agent.unique_id}.jpg"
        full_path = os.path.join(upload_folder, filename)

        if photo_base64 and photo_base64.startswith("data:image"):
            header, encoded = photo_base64.split(",", 1)
            data = base64.b64decode(encoded)
            with open(full_path, "wb") as f:
                f.write(data)
            photo_rel_path = f"uploads/{filename}"
        elif photo_file and photo_file.filename:
            photo_file.save(full_path)
            photo_rel_path = f"uploads/{filename}"

        # Mise à jour de l'agent existant
        agent.fonction = fonction
        agent.service = service or agent.service
        agent.telephone = telephone or agent.telephone
        if photo_rel_path:
            agent.photo_path = photo_rel_path

        agent.qr_payload = generate_qr_payload(agent.unique_id, agent.service)

        db.session.commit()

        flash(f"Badge de {agent.prenom} {agent.nom} créé avec succès.", "success")
        return redirect(url_for("badges.library") if current_user.is_authenticated and getattr(current_user, 'role', None) == 'admin'
                        else url_for("pointage.scan"))

    return render_template("badges/create.html")

@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit(id):
    emp = Employee.query.get_or_404(id)

    if request.method == "POST":
        nom = request.form.get("nom", "").strip().upper()
        prenom = request.form.get("prenom", "").strip().title()
        service = request.form.get("service", "").strip()
        matricule = request.form.get("matricule", "").strip()

        # Anti-doublon (sauf soi-même)
        existing = Employee.query.filter(
            Employee.nom == nom,
            Employee.prenom == prenom,
            Employee.id != emp.id
        ).first()
        if existing:
            flash("Ce Nom + Prénom est déjà utilisé par un autre agent.", "danger")
            return redirect(url_for("badges.edit", id=id))

        emp.nom = nom
        emp.prenom = prenom
        emp.fonction = request.form.get("fonction", "").strip() or None
        emp.service = service
        emp.matricule = matricule
        emp.telephone = request.form.get("telephone", "").strip() or None

        # Mise à jour photo si fournie
        photo_file = request.files.get("photo")
        photo_base64 = request.form.get("photo_base64")
        if photo_file or photo_base64:
            new_path = save_photo(photo_file, photo_base64, emp.unique_id)
            if new_path:
                emp.photo_path = new_path

        # Recalcul QR si service change
        emp.qr_payload = generate_qr_payload(emp.unique_id, service)

        db.session.commit()
        flash("Badge mis à jour avec succès.", "success")
        return redirect(url_for("badges.library"))

    return render_template("badges/edit.html", employee=emp)

@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete(id):
    emp = Employee.query.get_or_404(id)
    emp.is_active = False  # Soft delete
    db.session.commit()
    flash(f"Badge de {emp.prenom} {emp.nom} supprimé.", "info")
    return redirect(url_for("badges.library"))

@bp.route("/download/<int:id>")
@login_required
def download_pdf(id):
    emp = Employee.query.get_or_404(id)

    # QR
    qr_buffer = create_qr_image(emp.qr_payload)

    # Chemin photo absolu
    photo_full = None
    if emp.photo_path:
        photo_full = os.path.join(current_app.root_path, "static", emp.photo_path)

    pdf_buffer = generate_badge_pdf(emp, photo_full, qr_buffer)

    filename = f"Badge_{emp.unique_id}_{emp.nom}_{emp.prenom}.pdf"
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename
    )