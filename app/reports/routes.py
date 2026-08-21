from datetime import datetime, time
from io import BytesIO
from flask import Blueprint, render_template, request, send_file, flash, redirect, url_for
from flask_login import login_required
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
from app.extensions import db
from app.models import Employee, Attendance
from app.config import Config

bp = Blueprint("reports", __name__, url_prefix="/reports")


@bp.route("/")
@login_required
def index():
    return render_template("reports/index.html")


@bp.route("/search")
@login_required
def search():
    """Recherche filtrée des pointages"""
    nom = request.args.get("nom", "").strip()
    prenom = request.args.get("prenom", "").strip()
    matricule = request.args.get("matricule", "").strip()
    status = request.args.get("status", "").strip()
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    time_from = request.args.get("time_from")
    time_to = request.args.get("time_to")

    query = Attendance.query.join(Employee)

    if nom:
        query = query.filter(Employee.nom.ilike(f"%{nom}%"))
    if prenom:
        query = query.filter(Employee.prenom.ilike(f"%{prenom}%"))
    if matricule:
        query = query.filter(Employee.matricule.ilike(f"%{matricule}%"))
    if status:
        query = query.filter(Attendance.status == status)
    if date_from:
        query = query.filter(db.func.date(Attendance.timestamp) >= date_from)
    if date_to:
        query = query.filter(db.func.date(Attendance.timestamp) <= date_to)
    if time_from:
        query = query.filter(db.func.time(Attendance.timestamp) >= time_from)
    if time_to:
        query = query.filter(db.func.time(Attendance.timestamp) <= time_to)

    attendances = query.order_by(Attendance.timestamp.desc()).limit(500).all()

    # Calcul du cumul des retards
    total_late_minutes = sum(a.late_minutes or 0 for a in attendances)

    return render_template(
        "reports/search_results.html",
        attendances=attendances,
        total_late_minutes=total_late_minutes,
        filters=request.args
    )


@bp.route("/export-excel", methods=["POST"])
@login_required
def export_excel():
    """Génère un fichier Excel avec filtres + cumul des retards"""
    nom = request.form.get("nom", "").strip()
    prenom = request.form.get("prenom", "").strip()
    matricule = request.form.get("matricule", "").strip()
    unique_id = request.form.get("unique_id", "").strip()
    service = request.form.get("service", "").strip()
    status = request.form.get("status", "").strip()
    date_from = request.form.get("date_from")
    date_to = request.form.get("date_to")
    time_from = request.form.get("time_from")
    time_to = request.form.get("time_to")

    query = Attendance.query.join(Employee)

    if nom:
        query = query.filter(Employee.nom.ilike(f"%{nom}%"))
    if prenom:
        query = query.filter(Employee.prenom.ilike(f"%{prenom}%"))
    if matricule:
        query = query.filter(Employee.matricule.ilike(f"%{matricule}%"))
    if unique_id:
        query = query.filter(Employee.unique_id.ilike(f"%{unique_id}%"))
    if service:
        query = query.filter(Employee.service.ilike(f"%{service}%"))
    if status:
        query = query.filter(Attendance.status == status)
    if date_from:
        query = query.filter(db.func.date(Attendance.timestamp) >= date_from)
    if date_to:
        query = query.filter(db.func.date(Attendance.timestamp) <= date_to)
    if time_from:
        query = query.filter(db.func.time(Attendance.timestamp) >= time_from)
    if time_to:
        query = query.filter(db.func.time(Attendance.timestamp) <= time_to)

    attendances = query.order_by(Attendance.timestamp.desc()).all()

    # ===== Création du fichier Excel =====
    wb = Workbook()
    ws = wb.active
    ws.title = "Pointages"

    # Styles
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="293A8A")
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    center = Alignment(horizontal="center", vertical="center")

    # En-têtes
    headers = [
        "Date", "Heure", "Nom", "Prénom", "Matricule", "Service",
        "Type", "Statut", "Retard (min)", "Latitude", "Longitude"
    ]
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center
        cell.border = thin_border

    # Données
    total_late = 0
    for row_idx, att in enumerate(attendances, 2):
        total_late += att.late_minutes or 0

        ws.cell(row=row_idx, column=1, value=att.timestamp.strftime("%d/%m/%Y")).border = thin_border
        ws.cell(row=row_idx, column=2, value=att.timestamp.strftime("%H:%M:%S")).border = thin_border
        ws.cell(row=row_idx, column=3, value=att.employee.nom).border = thin_border
        ws.cell(row=row_idx, column=4, value=att.employee.prenom).border = thin_border
        ws.cell(row=row_idx, column=5, value=att.employee.matricule).border = thin_border
        ws.cell(row=row_idx, column=6, value=att.employee.service).border = thin_border
        ws.cell(row=row_idx, column=7, value=att.type).border = thin_border
        ws.cell(row=row_idx, column=8, value=att.status).border = thin_border
        ws.cell(row=row_idx, column=9, value=att.late_minutes or 0).border = thin_border
        ws.cell(row=row_idx, column=10, value=att.latitude or "").border = thin_border
        ws.cell(row=row_idx, column=11, value=att.longitude or "").border = thin_border

    # Ligne de cumul
    last_row = len(attendances) + 3
    ws.cell(row=last_row, column=8, value="CUMUL RETARDS (minutes)").font = Font(bold=True)
    ws.cell(row=last_row, column=9, value=total_late).font = Font(bold=True, color="EA3F26")

    # Heures de retard
    hours = total_late // 60
    minutes = total_late % 60
    ws.cell(row=last_row + 1, column=8, value="CUMUL RETARDS (heures)").font = Font(bold=True)
    ws.cell(row=last_row + 1, column=9, value=f"{hours}h {minutes:02d}min").font = Font(bold=True, color="EA3F26")

    # Largeur des colonnes
    for col in range(1, 12):
        ws.column_dimensions[get_column_letter(col)].width = 15

    # Sauvegarde en mémoire
    output = BytesIO()
    wb.save(output)
    output.seek(0)

    filename = f"Rapport_Pointage_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"

    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=filename
    )