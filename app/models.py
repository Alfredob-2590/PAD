from datetime import datetime
from app.extensions import db
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    type = db.Column(db.String(20), nullable=False)          # arrivee, depart, pause_depart, pause_retour
    status = db.Column(db.String(30))                        # a_lheure, retard, pause_ok, pause_depasse
    late_minutes = db.Column(db.Integer, default=0)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    address = db.Column(db.String(255))

    employee = db.relationship('Employee', backref=db.backref('attendances', lazy='dynamic'))

    def __repr__(self):
        return f"<Attendance {self.employee_id} {self.type} {self.timestamp}>"
        

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    name = db.Column(db.String(100))
    role = db.Column(db.String(20), default="agent")  # admin, rh, agent

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)




class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    unique_id = db.Column(db.String(20), unique=True, nullable=False)
    nom = db.Column(db.String(80), nullable=False)
    prenom = db.Column(db.String(80), nullable=False)
    fonction = db.Column(db.String(100))
    service = db.Column(db.String(80), nullable=False)
    matricule = db.Column(db.String(30), unique=True, nullable=False)
    telephone = db.Column(db.String(20))
    photo_path = db.Column(db.String(255))
    qr_payload = db.Column(db.String(60), unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    __table_args__ = (
        db.UniqueConstraint("nom", "prenom", name="uq_nom_prenom"),
    )

    def __repr__(self):
        return f"<Employee {self.prenom} {self.nom}>"

