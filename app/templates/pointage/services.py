from datetime import datetime, time, timedelta
from app.extensions import db
from app.models import Employee, Attendance, Leave
from app.config import Config


def has_leave_on_date(employee_id, target_date):
    """Vérifie si l'employé a une absence validée qui couvre la date"""
    leave = Leave.query.filter(
        Leave.employee_id == employee_id,
        Leave.approved == True,
        Leave.start_date <= target_date,
        Leave.end_date >= target_date
    ).first()
    return leave


def get_day_attendances(employee_id, target_date):
    """Récupère les pointages d'un agent pour une date donnée"""
    return Attendance.query.filter(
        Attendance.employee_id == employee_id,
        db.func.date(Attendance.timestamp) == target_date,
        Attendance.is_deleted == False
    ).all()


def process_daily_attendance(target_date=None):
    """
    Traitement automatique de fin de journée.
    À lancer manuellement depuis l'admin ou via un planificateur.

    Règles :
    - Aucun pointage + pas d'Agenda → absence_injustifiee
    - Aucun pointage + Agenda → absence_justifiee
    - Arrivée sans Départ → départ automatique à WORK_END
    - Pointage pendant une absence validée → conflit
    """
    if target_date is None:
        target_date = datetime.now().date() - timedelta(days=1)

    employees = Employee.query.filter_by(is_active=True).all()

    results = {
        "absences_injustifiees": 0,
        "absences_justifiees": 0,
        "depart_auto": 0,
        "conflits": 0
    }

    for emp in employees:
        atts = get_day_attendances(emp.id, target_date)
        types = [a.type for a in atts]
        leave = has_leave_on_date(emp.id, target_date)

        # ----- Cas 1 : Aucun pointage -----
        if not atts:
            if leave:
                att = Attendance(
                    employee_id=emp.id,
                    timestamp=datetime.combine(target_date, time(8, 0)),
                    type="absence",
                    status="absence_justifiee",
                    late_minutes=0,
                    comment=f"Absence justifiée – {leave.type} (Agenda)"
                )
                db.session.add(att)
                results["absences_justifiees"] += 1
            else:
                att = Attendance(
                    employee_id=emp.id,
                    timestamp=datetime.combine(target_date, time(8, 0)),
                    type="absence",
                    status="absence_injustifiee",
                    late_minutes=0,
                    comment="Absence non justifiée – aucun pointage et aucun enregistrement Agenda"
                )
                db.session.add(att)
                results["absences_injustifiees"] += 1
            continue

        # ----- Cas 2 : Arrivée sans Départ → départ auto -----
        if "arrivee" in types and "depart" not in types:
            work_end = getattr(Config, "WORK_END", time(15, 30))
            att = Attendance(
                employee_id=emp.id,
                timestamp=datetime.combine(target_date, work_end),
                type="depart",
                status="depart_auto",
                late_minutes=0,
                comment="Départ généré automatiquement (non pointé)"
            )
            db.session.add(att)
            results["depart_auto"] += 1

        # ----- Cas 3 : Pointage pendant une absence validée → conflit -----
        if atts and leave:
            for a in atts:
                if a.status not in ["absence_justifiee", "absence_injustifiee"]:
                    a.status = "pointage_en_periode_absence"
                    extra = f" | Conflit : agent en {leave.type} selon Agenda"
                    a.comment = (a.comment or "") + extra
                    a.is_revised = True
                    results["conflits"] += 1

    db.session.commit()
    return results