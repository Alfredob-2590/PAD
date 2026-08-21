from datetime import datetime
from flask import Blueprint, render_template, request, flash, redirect, url_for
from flask_login import login_required
from app.extensions import db
from app.models import Employee, Leave

bp = Blueprint("agenda", __name__, url_prefix="/agenda")

@bp.route("/")
@login_required
def index():
    leaves = Leave.query.order_by(Leave.start_date.desc()).all()
    employees = Employee.query.filter_by(is_active=True).order_by(Employee.nom).all()
    return render_template("agenda/index.html", leaves=leaves, employees=employees)

@bp.route("/create", methods=["POST"])
@login_required
def create():
    employee_id = request.form.get("employee_id")
    leave_type = request.form.get("type")
    start_date = request.form.get("start_date")
    end_date = request.form.get("end_date")
    reason = request.form.get("reason")

    if not all([employee_id, leave_type, start_date, end_date]):
        flash("Tous les champs obligatoires doivent être remplis.", "danger")
        return redirect(url_for("agenda.index"))

    leave = Leave(
        employee_id=int(employee_id),
        type=leave_type,
        start_date=datetime.strptime(start_date, "%Y-%m-%d").date(),
        end_date=datetime.strptime(end_date, "%Y-%m-%d").date(),
        reason=reason or None,
        approved=True
    )
    db.session.add(leave)
    db.session.commit()
    flash("Absence enregistrée avec succès.", "success")
    return redirect(url_for("agenda.index"))

@bp.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete(id):
    leave = Leave.query.get_or_404(id)
    db.session.delete(leave)
    db.session.commit()
    flash("Entrée supprimée.", "info")
    return redirect(url_for("agenda.index"))