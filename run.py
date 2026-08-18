from app import create_app
from app.extensions import db
from app.models import User

app = create_app()

@app.cli.command("init-db")
def init_db():
    """Initialise la base et crée un admin par défaut"""
    db.create_all()
    
    if not User.query.filter_by(email="ecobusiness.production@gmail.com").first():
        admin = User(
            email="ecobusiness.production@gmail.com",
            name="Administrateur PAD",
            role="admin"
        )
        admin.set_password("Admin@2026")
        db.session.add(admin)
        db.session.commit()
        print("Utilisateur admin créé → admin@pad.org / Admin@2026")
    else:
        print("Base déjà initialisée.")

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)