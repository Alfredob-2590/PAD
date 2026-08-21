from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.models import User, Employee
from app.extensions import db

bp = Blueprint("auth", __name__, url_prefix="/auth")

@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if hasattr(current_user, 'role') and current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("member.badge"))

    if request.method == "POST":
        login_type = request.form.get("login_type", "admin")  # admin ou agent
        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "").strip()

        # ---------- Connexion Administrateur ----------
        if login_type == "admin":
            user = User.query.filter_by(email=identifier.lower()).first()
            if user and user.check_password(password):
                login_user(user, remember=True)
                flash(f"Bienvenue {user.name} !", "success")
                return redirect(url_for("admin.dashboard"))
            flash("Email ou mot de passe administrateur incorrect.", "danger")

        # ---------- Connexion Agent (Nom + Matricule) ----------
        else:
            # On cherche par Nom (insensible à la casse) + Matricule
            emp = Employee.query.filter(
                db.func.lower(Employee.nom) == identifier.lower(),
                Employee.matricule == password,
                Employee.is_active == True
            ).first()

            if emp:
                # On crée / récupère un User temporaire lié à l'employé
                # Pour simplifier on utilise un User avec role="agent"
                agent_user = User.query.filter_by(email=f"agent_{emp.matricule}@pad.local").first()
                if not agent_user:
                    agent_user = User(
                        email=f"agent_{emp.matricule}@pad.local",
                        name=f"{emp.prenom} {emp.nom}",
                        role="agent"
                    )
                    agent_user.set_password(emp.matricule)  # juste pour cohérence
                    db.session.add(agent_user)
                    db.session.commit()

                # On stocke l'id employé en session
                from flask import session
                session["employee_id"] = emp.id

                login_user(agent_user, remember=True)
                return redirect(url_for("member.badge"))

            flash("Nom ou matricule incorrect.", "danger")

    return render_template("auth/login.html")

@bp.route("/logout")
@login_required
def logout():
    from flask import session
    session.pop("employee_id", None)
    logout_user()
    flash("Vous êtes déconnecté.", "info")
    return redirect(url_for("pointage.scan"))