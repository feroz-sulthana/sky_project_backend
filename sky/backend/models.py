from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()

# -------------------- ADMIN --------------------
class Admin(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

    opportunities = db.relationship('Opportunity', backref='admin', lazy=True)


# -------------------- OPPORTUNITY --------------------
class Opportunity(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(200), nullable=False)
    duration = db.Column(db.String(100), nullable=False)
    start_date = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)

    skills = db.Column(db.Text, nullable=False)  # comma separated
    category = db.Column(db.String(100), nullable=False)
    future_opportunities = db.Column(db.Text, nullable=False)

    max_applicants = db.Column(db.Integer, nullable=True)

    admin_id = db.Column(db.Integer, db.ForeignKey('admin.id'), nullable=False)


# -------------------- RESET TOKEN --------------------
class PasswordResetToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120))
    token = db.Column(db.String(200))
    expires_at = db.Column(db.DateTime)