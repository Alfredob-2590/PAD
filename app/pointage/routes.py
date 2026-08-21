from datetime import datetime, date, timedelta
from functools import wraps

from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    current_app,
    flash,
    redirect,
    url_for
)
from flask_login import login_required, current_user

from app.extensions import db
from app.models import Employee, Attendance, Leave
from app.config import Config
from app.pointage.services import process_daily_attendance

bp = Blueprint("pointage", __name__, url_prefix="/pointage")


# ============================================================
# Décorateur admin
# ============================================================
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            flash("Accès réservé aux administrateurs.", "danger")
            return redirect(url_for("pointage.library"))
        return f(*args, **kwargs)
    return decorated_function


# ============================================================
# Fonctions utilitaires
# ============================================================
def get_local_now():
    return datetime.now()


def get_today_attendances(employee_id):
    today = get_local_now().date()
    return (
        Attendance.query
        .filter(
            Attendance.employee_id == employee_id,
            db.func.date(Attendance.timestamp) == today,
            Attendance.is_deleted == False
        )
        .order_by(Attendance.timestamp)
        .all()
    )


def calculate_status_and_validate(now, pointage_type, employee_id):
    """
    Retourne : (status, late_minutes, error_message, auto_create_arrivee)
    """
    today_atts = get_today_attendances(employee_id)
    types_today = [a.type for a in today_atts]

    # Double Arrivée interdite
    if pointage_type == "arrivee" and "arrivee" in types_today:
        return None, 0, "Vous avez déjà pointé votre arrivée aujourd'hui.", False

    # Double Départ interdit
    if pointage_type == "depart" and "depart" in types_today:
        return None, 0, "Vous avez déjà pointé votre départ aujourd'hui.", False

    # Départ sans Arrivée → on accepte + on créera automatiquement l'arrivée
    auto_create = False
    if pointage_type == "depart" and "arrivee" not in types_today:
        auto_create = True
        return "anomalie_oublie_arrivee", 0, None, auto_create

    # Calcul normal
    status = "a_lheure"
    late_minutes = 0

    if pointage_type == "arrivee":
        if now.time() > Config.WORK_START:
            delta = datetime.combine(now.date(), now.time()) - datetime.combine(now.date(), Config.WORK_START)
            late_minutes = int(delta.total_seconds() // 60)
            status = "retard"

    elif pointage_type == "pause_retour":
        last_pause = next((a for a in reversed(today_atts) if a.type == "pause_depart"), None)
        if last_pause:
            minutes = int((now - last_pause.timestamp).total_seconds() // 60)
            if minutes > Config.PAUSE_MAX_MINUTES:
                status = "pause_depasse"
                late_minutes = minutes - Config.PAUSE_MAX_MINUTES
            else:
                status = "pause_ok"

    return status, late_minutes, None, auto_create


def send_anomaly_notification(employee, pointage_type, timestamp):
    """Envoie une notification (pour l'instant affichée dans le terminal)"""
    try:
        body = f"""
=== NOTIFICATION ANOMALIE ===
Agent          : {employee.prenom} {employee.nom}
Matricule      : {employee.matricule}
Service        : {employee.service}
Type           : {pointage_type}
Date/Heure     : {timestamp.strftime('%d/%m/%Y à %H:%M')}
Arrivée auto créée à 07h30 (oublie_arrivee)
=============================
"""
        print(body)
    except Exception as e:
        current_app.logger.error(f"Erreur notification : {e}")


# ============================================================
# Routes principales
# ============================================================
@bp.route("/scan")

def scan():
    return render_template("pointage/scan.html")


@bp.route("/scan/process", methods=["POST"])
# @login_required   # Réactivez plus tard si besoin
def scan_process():
    try:
        data = request.get_json(force=True, silent=True) or {}
        payload = (data.get("qr") or "").strip()
        pointage_type = data.get("type", "arrivee")
        lat = data.get("lat")
        lng = data.get("lng")

        if not payload:
            return jsonify({"success": False, "error": "QR code vide"}), 400

        emp = Employee.query.filter_by(qr_payload=payload, is_active=True).first()
        if not emp:
            return jsonify({"success": False, "error": f"Badge inconnu : {payload}"}), 404

        now = get_local_now()

        # Vérification Agenda (conflit)
        leave = Leave.query.filter(
            Leave.employee_id == emp.id,
            Leave.approved == True,
            Leave.start_date <= now.date(),
            Leave.end_date >= now.date()
        ).first()

        status, late_minutes, error_msg, auto_create = calculate_status_and_validate(
            now, pointage_type, emp.id
        )

        if error_msg:
            return jsonify({"success": False, "error": error_msg}), 400

        # Si l'agent a une absence validée → on marque le conflit
        if leave and pointage_type in ["arrivee", "depart", "pause_depart", "pause_retour"]:
            status = "pointage_en_periode_absence"

        # Création automatique de l'arrivée oubliée
        if auto_create:
            auto_arrivee = Attendance(
                employee_id=emp.id,
                timestamp=datetime.combine(now.date(), Config.WORK_START),
                type="arrivee",
                status="oublie_arrivee",
                late_minutes=0,
                latitude=None,
                longitude=None
            )
            db.session.add(auto_arrivee)
            send_anomaly_notification(emp, pointage_type, now)

        # Enregistrement du pointage
        att = Attendance(
            employee_id=emp.id,
            timestamp=now,
            type=pointage_type,
            status=status,
            late_minutes=late_minutes or 0,
            latitude=lat,
            longitude=lng,
            comment=f"Conflit Agenda ({leave.type})" if leave else None
        )
        db.session.add(att)
        db.session.commit()

        type_labels = {
            "arrivee": "Arrivée",
            "depart": "Départ",
            "pause_depart": "Départ pause",
            "pause_retour": "Retour pause"
        }

        message = f"{type_labels.get(pointage_type, pointage_type)} enregistrée pour {emp.prenom} {emp.nom}"

        if auto_create:
            message += " — ⚠️ Arrivée manquante créée automatiquement (07h30)"
        elif leave:
            message += f" — ⚠️ Conflit : agent en {leave.type} selon Agenda"
        elif late_minutes and late_minutes > 0:
            message += f" — Retard de {late_minutes} min"

        return jsonify({
            "success": True,
            "message": message,
            "employee": f"{emp.prenom} {emp.nom}",
            "status": status,
            "late_minutes": late_minutes,
            "auto_created_arrivee": auto_create
        })

    except Exception as e:
        db.session.rollback()
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": f"Erreur serveur : {str(e)}"}), 500


@bp.route("/library")
@login_required
def library():
    query = (
        Attendance.query
        .join(Employee)
        .filter(Attendance.is_deleted == False)
        .order_by(Attendance.timestamp.desc())
        .limit(300)
    )
    attendances = query.all()
    return render_template("pointage/library.html", attendances=attendances)


@bp.route("/test-scan", methods=["GET", "POST"])
def test_scan():
    if request.method == "GET":
        return jsonify({"success": True, "message": "La route fonctionne !"})
    data = request.get_json(silent=True) or {}
    return jsonify({"success": True, "message": "POST reçu", "data_received": data})


# ============================================================
# Routes Administration
# ============================================================
@bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_attendance(id):
    att = Attendance.query.get_or_404(id)

    if request.method == "POST":
        new_date = request.form.get("date")
        new_time = request.form.get("time")

        if new_date and new_time:
            try:
                new_timestamp = datetime.strptime(f"{new_date} {new_time}", "%Y-%m-%d %H:%M")
                att.timestamp = new_timestamp
            except ValueError:
                flash("Format de date/heure invalide.", "danger")
                return redirect(url_for("pointage.edit_attendance", id=id))

        att.type = request.form.get("type")
        att.status = request.form.get("status")
        att.late_minutes = int(request.form.get("late_minutes") or 0)
        att.comment = request.form.get("comment") or None

        att.is_revised = True
        att.revised_by = current_user.name or current_user.email
        att.revised_at = datetime.now()

        db.session.commit()
        flash("Pointage modifié avec succès.", "success")
        return redirect(url_for("pointage.library"))

    return render_template("pointage/edit.html", att=att)


@bp.route("/comment/<int:id>", methods=["POST"])
@login_required
@admin_required
def add_comment(id):
    att = Attendance.query.get_or_404(id)
    comment = request.form.get("comment", "").strip()

    if not comment:
        flash("Le commentaire ne peut pas être vide.", "warning")
        return redirect(url_for("pointage.library"))

    att.comment = comment
    att.is_revised = True
    att.revised_by = current_user.name or current_user.email
    att.revised_at = datetime.now()

    db.session.commit()
    flash("Commentaire / révision ajouté.", "success")
    return redirect(url_for("pointage.library"))


@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@admin_required
def delete_attendance(id):
    att = Attendance.query.get_or_404(id)

    att.is_deleted = True
    att.comment = (att.comment or "") + f"\n[SUPPRIMÉ par {current_user.name} le {datetime.now().strftime('%d/%m/%Y %H:%M')}]"
    att.is_revised = True
    att.revised_by = current_user.name or current_user.email
    att.revised_at = datetime.now()

    db.session.commit()
    flash("Pointage supprimé (soft delete).", "info")
    return redirect(url_for("pointage.library"))


@bp.route("/admin/process-daily", methods=["GET", "POST"])
@login_required
@admin_required
def process_daily():
    if request.method == "POST":
        date_str = request.form.get("target_date")
        if date_str:
            target = datetime.strptime(date_str, "%Y-%m-%d").date()
        else:
            target = date.today() - timedelta(days=1)

        results = process_daily_attendance(target)

        # Stocker les résultats en session pour la page de détail
        from flask import session
        session["daily_results"] = results

        return redirect(url_for("pointage.process_daily_results"))

    return render_template("pointage/process_daily.html")


@bp.route("/admin/process-daily/results")
@login_required
@admin_required
def process_daily_results():
    from flask import session
    results = session.get("daily_results")
    if not results:
        flash("Aucun résultat de traitement disponible. Lancez d'abord le traitement.", "warning")
        return redirect(url_for("pointage.process_daily"))
    return render_template("pointage/process_daily_results.html", results=results)


@bp.route("/admin/process-daily/notify", methods=["POST"])
@login_required
@admin_required
def process_daily_notify():
    """Envoie un email de notification au groupe sélectionné"""
    from flask import session
    results = session.get("daily_results")
    if not results:
        flash("Session expirée. Relancez le traitement.", "warning")
        return redirect(url_for("pointage.process_daily"))

    group = request.form.get("group")  # absences_injustifiees, absences_justifiees, etc.
    details = results.get("details", {}).get(group, [])

    if not details:
        flash("Aucun agent dans ce groupe.", "info")
        return redirect(url_for("pointage.process_daily_results"))

    # Envoi des notifications (log + email si configuré)
    sent = 0
    for agent in details:
        email = agent.get("email")
        if email:
            try:
                _send_notification_email(agent, group, results.get("target_date", ""))
                sent += 1
            except Exception as e:
                current_app.logger.error(f"Erreur email {email}: {e}")
        else:
            # Affiche dans le terminal si pas d'email
            print(f"[NOTIFY] {agent['prenom']} {agent['nom']} ({agent['matricule']}) - pas d'email")

    flash(f"Notifications traitées : {sent} email(s) envoyé(s) sur {len(details)} agent(s).", "success")
    return redirect(url_for("pointage.process_daily_results"))


def _send_notification_email(agent, group, target_date):
    """Envoi simple d'email (adaptable avec Flask-Mail)"""
    labels = {
        "absences_injustifiees": "Absence injustifiée",
        "absences_justifiees": "Absence justifiée",
        "depart_auto": "Départ non pointé (généré automatiquement)",
        "conflits": "Conflit pointage / Agenda"
    }
    subject = f"[PAD Pointage] {labels.get(group, 'Notification')} — {target_date}"
    body = f"""
Bonjour {agent['prenom']} {agent['nom']},

Une notification a été générée suite au traitement journalier du {target_date}.

Type        : {labels.get(group, group)}
Matricule   : {agent['matricule']}
Service     : {agent['service']}

Merci de vous rapprocher de votre responsable si nécessaire.

— Système PAD Pointage
"""
    print("=== EMAIL NOTIFICATION ===")
    print(f"To: {agent.get('email')}")
    print(f"Subject: {subject}")
    print(body)
    print("==========================")
    # Ici vous pourrez brancher Flask-Mail / SMTP réel