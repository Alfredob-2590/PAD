from datetime import datetime, time, timedelta
from flask import (
    Blueprint, render_template, request, jsonify,
    current_app, flash, redirect, url_for
)
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Employee, Attendance
from app.config import Config

bp = Blueprint("pointage", __name__, url_prefix="/pointage")


def get_local_now():
    """Retourne l'heure locale (ajuste si besoin avec un fuseau)"""
    return datetime.now()


def calculate_status(now: datetime, pointage_type: str, employee_id: int):
    """
    Calcule le statut et les minutes de retard.
    Retourne (status, late_minutes)
    """
    t = now.time()
    today = now.date()

    if pointage_type == "arrivee":
        if t <= Config.WORK_START:
            return "a_lheure", 0
        delta = datetime.combine(today, t) - datetime.combine(today, Config.WORK_START)
        return "retard", int(delta.total_seconds() // 60)

    if pointage_type == "depart":
        # On peut affiner plus tard (départ anticipé, etc.)
        return "ok", 0

    if pointage_type == "pause_depart":
        return "pause_ok", 0

    if pointage_type == "pause_retour":
        # Chercher le dernier départ pause du jour
        last_pause = (
            Attendance.query
            .filter(
                Attendance.employee_id == employee_id,
                Attendance.type == "pause_depart",
                db.func.date(Attendance.timestamp) == today
            )
            .order_by(Attendance.timestamp.desc())
            .first()
        )

        if not last_pause:
            return "pause_ok", 0

        delta = now - last_pause.timestamp
        minutes = int(delta.total_seconds() // 60)

        if minutes > Config.PAUSE_MAX_MINUTES:
            return "pause_depasse", minutes - Config.PAUSE_MAX_MINUTES
        return "pause_ok", 0

    return "ok", 0


@bp.route("/scan")
@login_required
def scan():
    return render_template("pointage/scan.html")


@bp.route("/scan/process", methods=["POST"])
@login_required
def scan_process():
    data = request.get_json(silent=True) or {}
    payload = (data.get("qr") or "").strip()
    pointage_type = data.get("type", "arrivee")
    lat = data.get("lat")
    lng = data.get("lng")

    if not payload:
        return jsonify({"success": False, "error": "QR code vide"}), 400

    # Recherche de l'employé
    emp = Employee.query.filter_by(qr_payload=payload, is_active=True).first()
    if not emp:
        return jsonify({"success": False, "error": "Badge inconnu ou inactif"}), 404

    now = get_local_now()
    status, late_minutes = calculate_status(now, pointage_type, emp.id)

    # Enregistrement
    att = Attendance(
        employee_id=emp.id,
        timestamp=now,
        type=pointage_type,
        status=status,
        late_minutes=late_minutes,
        latitude=lat,
        longitude=lng
    )
    db.session.add(att)
    db.session.commit()

    # Message de retour
    type_labels = {
        "arrivee": "Arrivée",
        "depart": "Départ",
        "pause_depart": "Départ pause",
        "pause_retour": "Retour pause"
    }

    message = f"{type_labels.get(pointage_type, pointage_type)} enregistrée pour {emp.prenom} {emp.nom}"

    if late_minutes > 0:
        message += f" — Retard de {late_minutes} min"

    return jsonify({
        "success": True,
        "message": message,
        "employee": f"{emp.prenom} {emp.nom}",
        "matricule": emp.matricule,
        "status": status,
        "late_minutes": late_minutes,
        "timestamp": now.strftime("%d/%m/%Y %H:%M:%S")
    })


@bp.route("/library")
@login_required
def library():
    # Derniers 200 pointages
    attendances = (
        Attendance.query
        .join(Employee)
        .order_by(Attendance.timestamp.desc())
        .limit(200)
        .all()
    )
    return render_template("pointage/library.html", attendances=attendances)