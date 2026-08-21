from datetime import date, datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Employee, Attendance
import uuid
from calendar import monthrange
from io import BytesIO
from flask import send_file
from app.models import Employee, Attendance
from app.extensions import db
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm, cm
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white, black
from flask import request, send_file
from flask_login import current_user, login_required
from app.utils.qr import create_qr_image

from reportlab.lib.utils import ImageReader
from io import BytesIO
import os
from flask import current_app
from app.utils.watermark import make_faded_logo
bp = Blueprint("admin", __name__, url_prefix="/admin")



def get_agents_without_late(date_from, date_to):
    """Agents actifs sans aucun retard (late_minutes > 0) sur la période"""
    agents = Employee.query.filter_by(is_active=True).order_by(Employee.nom).all()
    result = []

    for emp in agents:
        # Pointages avec retard sur la période
        late_count = (
            Attendance.query
            .filter(
                Attendance.employee_id == emp.id,
                Attendance.is_deleted == False,
                db.func.date(Attendance.timestamp) >= date_from,
                db.func.date(Attendance.timestamp) <= date_to,
                Attendance.late_minutes > 0
            )
            .count()
        )
        if late_count == 0:
            # Optionnel : exiger au moins un pointage sur la période
            has_activity = (
                Attendance.query
                .filter(
                    Attendance.employee_id == emp.id,
                    Attendance.is_deleted == False,
                    db.func.date(Attendance.timestamp) >= date_from,
                    db.func.date(Attendance.timestamp) <= date_to
                )
                .count()
            )
            if has_activity > 0:  # au moins une présence
                result.append(emp)
    return result


@bp.route("/assiduite")
@login_required
def assiduite():
    if current_user.role != "admin":
        return redirect(url_for("member.dashboard"))

    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    month = request.args.get("month")  # format YYYY-MM

    agents = []
    period_label = None

    if month:
        year, mon = map(int, month.split("-"))
        date_from = date(year, mon, 1)
        date_to = date(year, mon, monthrange(year, mon)[1])
        period_label = date_from.strftime("%B %Y")
        agents = get_agents_without_late(date_from, date_to)
    elif date_from and date_to:
        d_from = datetime.strptime(date_from, "%Y-%m-%d").date()
        d_to = datetime.strptime(date_to, "%Y-%m-%d").date()
        period_label = f"du {d_from.strftime('%d/%m/%Y')} au {d_to.strftime('%d/%m/%Y')}"
        agents = get_agents_without_late(d_from, d_to)

    return render_template(
        "admin/assiduite.html",
        agents=agents,
        period_label=period_label,
        date_from=date_from if isinstance(date_from, str) else (date_from.isoformat() if date_from else ""),
        date_to=date_to if isinstance(date_to, str) else (date_to.isoformat() if date_to else ""),
        month=month or ""
    )


@bp.route("/assiduite/certificat/<int:id>")
@login_required
def assiduite_certificat(id):
    if current_user.role != "admin":
        return redirect(url_for("member.dashboard"))

    emp = Employee.query.get_or_404(id)
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    period_label = request.args.get("period", "")

    if date_from and date_to:
        try:
            d_from = datetime.strptime(date_from, "%Y-%m-%d").date()
            d_to = datetime.strptime(date_to, "%Y-%m-%d").date()
            period_label = f"du {d_from.strftime('%d/%m/%Y')} au {d_to.strftime('%d/%m/%Y')}"
        except ValueError:
            pass

    buffer = generate_assiduite_certificate(emp, period_label)
    filename = f"Certificat_Assiduite_{emp.nom}_{emp.prenom}.pdf"
    return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name=filename)

@bp.route("/api/lookup-agent")
def lookup_agent():
    """Recherche un agent en poste par matricule ou nom+prénom"""
    matricule = request.args.get("matricule", "").strip()
    nom = request.args.get("nom", "").strip().upper()
    prenom = request.args.get("prenom", "").strip()

    agent = None
    if matricule:
        agent = Employee.query.filter_by(matricule=matricule, is_active=True).first()
    elif nom and prenom:
        agent = Employee.query.filter(
            db.func.upper(Employee.nom) == nom,
            db.func.lower(Employee.prenom) == prenom.lower(),
            Employee.is_active == True
        ).first()

    if not agent:
        return jsonify({"found": False})

    return jsonify({
        "found": True,
        "id": agent.id,
        "nom": agent.nom,
        "prenom": agent.prenom,
        "matricule": agent.matricule,
        "service": agent.service or "",
        "fonction": agent.fonction or "",
        "telephone": agent.telephone or "",
        "has_badge": bool(agent.qr_payload)
    })


def generate_assiduite_certificate(employee, period_label):
    """Certificat d'assiduité A4 paysage + logo PAD en fond fondu"""
    buffer = BytesIO()
    width, height = landscape(A4)
    c = canvas.Canvas(buffer, pagesize=landscape(A4))

    BLUE = HexColor("#293A8A")
    RED = HexColor("#EA3F26")
    GRAY = HexColor("#555555")
    LIGHT = HexColor("#F8FAFC")

    # Fond
    c.setFillColor(LIGHT)
    c.rect(0, 0, width, height, fill=1, stroke=0)

    # ===== LOGO EN FOND FONDU (centré) =====
    logo_path = os.path.join(current_app.root_path, "static", "img", "logo_pad.jpeg")
    if not os.path.exists(logo_path):
        logo_path = os.path.join(current_app.root_path, "static", "img", "logo_pad.png")

    faded = make_faded_logo(logo_path, max_size=(420, 420), opacity=38)
    if faded:
        logo_w, logo_h = 90*mm, 90*mm
        c.drawImage(
            ImageReader(faded),
            (width - logo_w) / 2,
            (height - logo_h) / 2 - 5*mm,
            width=logo_w,
            height=logo_h,
            mask="auto",
            preserveAspectRatio=True,
            anchor="c"
        )

    # Bandeau gauche
    c.setFillColor(BLUE)
    c.rect(0, 0, 18*mm, height, fill=1, stroke=0)
    c.setFillColor(RED)
    c.rect(18*mm, 0, 3*mm, height, fill=1, stroke=0)

    # Bandeau haut
    c.setFillColor(BLUE)
    c.rect(21*mm, height - 32*mm, width - 21*mm, 32*mm, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(width/2 + 10*mm, height - 12*mm, "POSITIVE ACTION FOR DEVELOPMENT — PAD")
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(width/2 + 10*mm, height - 24*mm, "CERTIFICAT D'ASSIDUITÉ")

    # Cadre
    c.setStrokeColor(BLUE)
    c.setLineWidth(1.5)
    c.rect(28*mm, 22*mm, width - 40*mm, height - 60*mm, fill=0, stroke=1)

    center_x = width/2 + 8*mm

    c.setFillColor(black)
    c.setFont("Helvetica", 12)
    c.drawCentredString(center_x, height - 55*mm, "Il est certifié par la présente que")

    c.setFillColor(BLUE)
    c.setFont("Helvetica-Bold", 22)
    full_name = f"{employee.prenom} {employee.nom}".upper()
    c.drawCentredString(center_x, height - 72*mm, full_name)

    c.setStrokeColor(RED)
    c.setLineWidth(2)
    name_width = c.stringWidth(full_name, "Helvetica-Bold", 22)
    c.line(center_x - name_width/2 - 5*mm, height - 76*mm,
           center_x + name_width/2 + 5*mm, height - 76*mm)

    c.setFillColor(GRAY)
    c.setFont("Helvetica", 11)
    c.drawCentredString(
        center_x, height - 88*mm,
        f"Matricule : {employee.matricule}    •    Service : {employee.service}"
    )

    c.setFillColor(black)
    c.setFont("Helvetica", 12)
    c.drawCentredString(center_x, height - 105*mm, "a fait preuve d'une assiduité exemplaire")
    c.drawCentredString(center_x, height - 113*mm, "en n'enregistrant aucun retard")

    period_text = f"durant la période {period_label}." if period_label else "durant la période de référence."
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(BLUE)
    c.drawCentredString(center_x, height - 124*mm, period_text)

    c.setFillColor(GRAY)
    c.setFont("Helvetica-Oblique", 9)
    c.drawCentredString(center_x, height - 138*mm, "Ce certificat est délivré au titre du système de pointage PAD.")

    c.setFillColor(black)
    c.setFont("Helvetica", 11)
    c.drawCentredString(center_x, height - 152*mm, f"Fait le {datetime.now().strftime('%d/%m/%Y')}")

    c.setFont("Helvetica", 10)
    c.drawString(45*mm, 48*mm, "Le Responsable RH")
    c.drawRightString(width - 35*mm, 48*mm, "La Direction")
    c.setStrokeColor(GRAY)
    c.setLineWidth(0.8)
    c.line(45*mm, 38*mm, 95*mm, 38*mm)
    c.line(width - 95*mm, 38*mm, width - 35*mm, 38*mm)

    c.setFillColor(BLUE)
    c.rect(21*mm, 0, width - 21*mm, 12*mm, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Helvetica", 8)
    c.drawCentredString(width/2 + 8*mm, 4.5*mm, "Document généré par le système PAD Pointage — Usage interne")

        # ===== QR CODE de vérification =====
       # ===== QR CODE centré, remonté de 10 mm =====
    period_safe = (period_label or "periode").replace(" ", "_")[:40]
    qr_payload = f"PAD-ASSIDUITE|{employee.unique_id}|{employee.matricule}|{period_safe}"

    try:
        qr_buffer = create_qr_image(qr_payload, size=180)
        qr_size = 28 * mm

        # Centré horizontalement + position verticale (bas + 10 mm par rapport à l’ancien emplacement)
        qr_x = (width - qr_size) / 2
        qr_y = 18*mm + 10*mm   # 28 mm depuis le bas → remonté de 10 mm

        c.drawImage(
            ImageReader(qr_buffer),
            qr_x,
            qr_y,
            width=qr_size,
            height=qr_size,
            mask="auto"
        )
        c.setFillColor(GRAY)
        c.setFont("Helvetica", 6)
        c.drawCentredString(width / 2, qr_y - 4*mm, "Vérification")
    except Exception as e:
        print("Erreur QR certificat :", e)

    c.save()
    buffer.seek(0)
    return buffer


@bp.route("/")
@bp.route("/dashboard")
@login_required
def dashboard():
    if current_user.role != "admin":
        return redirect(url_for("member.dashboard"))

    total_agents = Employee.query.filter_by(is_active=True).count()
    today = date.today()

    today_pointages = Attendance.query.filter(
        db.func.date(Attendance.timestamp) == today,
        Attendance.is_deleted == False
    ).count()

    return render_template(
        "admin/dashboard.html",
        total_agents=total_agents,
        today_pointages=today_pointages,
        now=datetime.now
    )


@bp.route("/agents")
@login_required
def agents():
    if current_user.role != "admin":
        return redirect(url_for("member.dashboard"))

    agents_list = (
        Employee.query
        .filter_by(is_active=True)
        .order_by(Employee.nom, Employee.prenom)
        .all()
    )
    return render_template("admin/agents.html", agents=agents_list)


@bp.route("/agents/create", methods=["POST"])
@login_required
def agents_create():
    if current_user.role != "admin":
        return redirect(url_for("member.dashboard"))

    nom = request.form.get("nom", "").strip().upper()
    prenom = request.form.get("prenom", "").strip().title()
    matricule = request.form.get("matricule", "").strip()
    service = request.form.get("service", "").strip()
    telephone = request.form.get("telephone", "").strip() or None
    email = request.form.get("email", "").strip() or None

    if not all([nom, prenom, matricule, service]):
        flash("Nom, Prénom, Matricule et Service sont obligatoires.", "danger")
        return redirect(url_for("admin.agents"))

    if Employee.query.filter_by(matricule=matricule).first():
        flash("Ce matricule existe déjà.", "danger")
        return redirect(url_for("admin.agents"))

    if Employee.query.filter_by(nom=nom, prenom=prenom).first():
        flash("Un agent avec ce Nom + Prénom existe déjà.", "danger")
        return redirect(url_for("admin.agents"))

    year = datetime.now().year
    unique_id = f"{year}-{str(uuid.uuid4().int)[:5].zfill(5)}"

    emp = Employee(
        unique_id=unique_id,
        nom=nom,
        prenom=prenom,
        matricule=matricule,
        service=service,
        telephone=telephone,
        email=email,
        fonction=None,
        photo_path=None,
        qr_payload=None,
        is_active=True
    )
    db.session.add(emp)
    db.session.commit()

    flash(f"Agent {prenom} {nom} ajouté avec succès.", "success")
    return redirect(url_for("admin.agents"))


@bp.route("/agents/delete/<int:id>", methods=["POST"])
@login_required
def agents_delete(id):
    if current_user.role != "admin":
        return redirect(url_for("member.dashboard"))

    emp = Employee.query.get_or_404(id)
    emp.is_active = False
    db.session.commit()
    flash(f"Agent {emp.prenom} {emp.nom} retiré des agents en poste.", "info")
    return redirect(url_for("admin.agents"))