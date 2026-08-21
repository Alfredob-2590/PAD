from datetime import datetime, time, timedelta
from app.extensions import db
from app.models import Employee, Attendance, Leave
from app.config import Config


def has_leave_on_date(employee_id, target_date):
    return Leave.query.filter(
        Leave.employee_id == employee_id,
        Leave.approved == True,
        Leave.start_date <= target_date,
        Leave.end_date >= target_date
    ).first()


def get_day_attendances(employee_id, target_date):
    return Attendance.query.filter(
        Attendance.employee_id == employee_id,
        db.func.date(Attendance.timestamp) == target_date,
        Attendance.is_deleted == False
    ).all()


def _agent_info(emp, motif=None):
    info = {
        "id": emp.id,
        "nom": emp.nom,
        "prenom": emp.prenom,
        "matricule": emp.matricule,
        "service": emp.service,
        "email": emp.email or "",
        "telephone": emp.telephone or ""
    }
    if motif:
        info["motif"] = motif
    return info


def process_daily_attendance(target_date=None):
    """
    1. Crée les enregistrements manquants (absences, départs auto, conflits)
    2. Retourne les TOTAUX RÉELS de la journée (y compris ce qui existait déjà)
    """
    if target_date is None:
        target_date = datetime.now().date() - timedelta(days=1)

    employees = Employee.query.filter_by(is_active=True).all()
    created = {
        "absences_injustifiees": 0,
        "absences_justifiees": 0,
        "depart_auto": 0,
        "conflits": 0
    }

    for emp in employees:
        atts = get_day_attendances(emp.id, target_date)
        types = [a.type for a in atts]
        statuses = [a.status for a in atts]
        leave = has_leave_on_date(emp.id, target_date)

        # ----- Aucun pointage "réel" (hors absences déjà créées) -----
        real_types = [t for t in types if t not in ("absence",)]
        has_absence_already = any(
            s in ("absence_injustifiee", "absence_justifiee") for s in statuses
        )

        if not real_types and not has_absence_already:
            if leave:
                db.session.add(Attendance(
                    employee_id=emp.id,
                    timestamp=datetime.combine(target_date, time(8, 0)),
                    type="absence",
                    status="absence_justifiee",
                    late_minutes=0,
                    comment=f"Absence justifiée – {leave.type} (Agenda)"
                ))
                created["absences_justifiees"] += 1
            else:
                db.session.add(Attendance(
                    employee_id=emp.id,
                    timestamp=datetime.combine(target_date, time(8, 0)),
                    type="absence",
                    status="absence_injustifiee",
                    late_minutes=0,
                    comment="Absence non justifiée – aucun pointage et aucun enregistrement Agenda"
                ))
                created["absences_injustifiees"] += 1
            continue

        # ----- Arrivée sans Départ -----
        if "arrivee" in types and "depart" not in types:
            work_end = getattr(Config, "WORK_END", time(15, 30))
            db.session.add(Attendance(
                employee_id=emp.id,
                timestamp=datetime.combine(target_date, work_end),
                type="depart",
                status="depart_auto",
                late_minutes=0,
                comment="Départ généré automatiquement (non pointé)"
            ))
            created["depart_auto"] += 1

        # ----- Conflit Agenda -----
        if real_types and leave:
            for a in atts:
                if a.status not in (
                    "absence_justifiee",
                    "absence_injustifiee",
                    "pointage_en_periode_absence"
                ):
                    a.status = "pointage_en_periode_absence"
                    a.comment = (a.comment or "") + f" | Conflit : agent en {leave.type} selon Agenda"
                    a.is_revised = True
                    created["conflits"] += 1
                    break

    db.session.commit()

    # ========== TOTAUX RÉELS de la journée (après traitement) ==========
    day_atts = (
        Attendance.query
        .join(Employee)
        .filter(
            db.func.date(Attendance.timestamp) == target_date,
            Attendance.is_deleted == False
        )
        .all()
    )

    details = {
        "absences_injustifiees": [],
        "absences_justifiees": [],
        "depart_auto": [],
        "conflits": []
    }

    seen = {k: set() for k in details}

    for att in day_atts:
        emp = att.employee
        if not emp:
            continue
        key = None
        if att.status == "absence_injustifiee":
            key = "absences_injustifiees"
        elif att.status == "absence_justifiee":
            key = "absences_justifiees"
        elif att.status == "depart_auto":
            key = "depart_auto"
        elif att.status == "pointage_en_periode_absence":
            key = "conflits"

        if key and emp.id not in seen[key]:
            seen[key].add(emp.id)
            details[key].append(_agent_info(emp, getattr(att, "comment", None)))

    results = {
        "absences_injustifiees": len(details["absences_injustifiees"]),
        "absences_justifiees": len(details["absences_justifiees"]),
        "depart_auto": len(details["depart_auto"]),
        "conflits": len(details["conflits"]),
        "created": created,  # ce qui a été créé lors de ce lancement
        "details": details,
        "target_date": target_date.strftime("%d/%m/%Y"),
        "target_date_iso": target_date.isoformat()
    }
    return results