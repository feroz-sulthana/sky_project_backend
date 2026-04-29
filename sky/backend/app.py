import re
import uuid
from datetime import datetime, timedelta

from flask import Flask, request, jsonify, session
from flask_login import (
    LoginManager,
    login_user,
    login_required,
    current_user,
    logout_user
)
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, Admin, Opportunity, PasswordResetToken


# ======================================================
# APP SETUP
# ======================================================
app = Flask(__name__)

app.config['SECRET_KEY'] = 'secretkey'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.permanent_session_lifetime = timedelta(minutes=20)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = None


with app.app_context():
    db.create_all()


@login_manager.user_loader
def load_user(user_id):
    return Admin.query.get(int(user_id))


# ======================================================
# VALIDATION
# ======================================================
def valid_email(email):
    return re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email)


# ======================================================
# US-1.1 — ADMIN SIGNUP
# ======================================================
@app.route('/api/admin/signup', methods=['POST'])
def signup():
    data = request.get_json() or {}

    name = data.get('full_name')
    email = data.get('email')
    password = data.get('password')
    confirm = data.get('confirm_password')

    if not all([name, email, password, confirm]):
        return jsonify({"error": "All fields required"}), 400

    if not valid_email(email):
        return jsonify({"error": "Invalid email"}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    if password != confirm:
        return jsonify({"error": "Passwords do not match"}), 400

    if Admin.query.filter_by(email=email).first():
        return jsonify({"error": "Account already exists"}), 409

    admin = Admin(
        full_name=name,
        email=email,
        password=generate_password_hash(password)
    )

    db.session.add(admin)
    db.session.commit()

    return jsonify({"message": "Account created successfully"}), 201


# ======================================================
# US-1.2 — ADMIN LOGIN
# ======================================================
@app.route('/api/admin/login', methods=['POST'])
def login():
    data = request.get_json() or {}

    email = data.get('email')
    password = data.get('password')
    remember = data.get('remember_me', False)

    if not email or not password:
        return jsonify({"error": "Invalid email or password"}), 400

    admin = Admin.query.filter_by(email=email).first()

    if not admin or not check_password_hash(admin.password, password):
        return jsonify({"error": "Invalid email or password"}), 401

    login_user(admin, remember=remember)
    session.permanent = remember

    if remember:
        app.permanent_session_lifetime = timedelta(days=7)

    return jsonify({
        "message": "Login successful",
        "admin_id": admin.id
    }), 200


# ======================================================
# LOGOUT
# ======================================================
@app.route('/api/admin/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    session.clear()
    return jsonify({"message": "Logged out"}), 200


# ======================================================
# US-1.3 — FORGOT PASSWORD
# ======================================================
@app.route('/api/admin/forgot-password', methods=['POST'])
def forgot_password():
    data = request.get_json() or {}
    email = data.get('email')

    response = {
        "message": "If the email is registered, a reset link has been generated."
    }

    admin = Admin.query.filter_by(email=email).first()

    if admin:
        token = str(uuid.uuid4())
        expiry = datetime.utcnow() + timedelta(hours=1)

        reset = PasswordResetToken(
            email=email,
            token=token,
            expires_at=expiry
        )

        db.session.add(reset)
        db.session.commit()

        print(f"RESET LINK: http://127.0.0.1:5000/api/admin/reset-password/{token}")

    return jsonify(response), 200


# ======================================================
# RESET PASSWORD
# ======================================================
@app.route('/api/admin/reset-password/<token>', methods=['POST'])
def reset_password(token):
    data = request.get_json() or {}
    new_password = data.get('password')

    if not new_password or len(new_password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    entry = PasswordResetToken.query.filter_by(token=token).first()

    if not entry:
        return jsonify({"error": "Invalid reset link"}), 400

    if datetime.utcnow() > entry.expires_at:
        return jsonify({"error": "Reset link expired"}), 400

    admin = Admin.query.filter_by(email=entry.email).first()

    if not admin:
        return jsonify({"error": "Admin not found"}), 404

    admin.password = generate_password_hash(new_password)

    db.session.delete(entry)
    db.session.commit()

    return jsonify({"message": "Password reset successful"}), 200


# ======================================================
# US-2.1 + US-2.3 — VIEW ALL OPPORTUNITIES (PERSISTED)
# ======================================================
@app.route('/api/opportunities', methods=['GET'])
@login_required
def get_opportunities():
    opps = Opportunity.query.filter_by(admin_id=current_user.id).all()

    return jsonify([
        {
            "id": o.id,
            "name": o.name,
            "category": o.category,
            "duration": o.duration,
            "start_date": o.start_date,
            "description": o.description
        }
        for o in opps
    ]), 200


# ======================================================
# US-2.2 — CREATE OPPORTUNITY
# ======================================================
@app.route('/api/opportunities', methods=['POST'])
@login_required
def create_opportunity():
    data = request.get_json() or {}

    required = [
        'name', 'duration', 'start_date',
        'description', 'skills', 'category',
        'future_opportunities'
    ]

    for f in required:
        if not data.get(f):
            return jsonify({"error": f"{f} required"}), 400

    categories = ["Technology", "Business", "Design", "Marketing", "Data Science", "Other"]

    if data['category'] not in categories:
        return jsonify({"error": "Invalid category"}), 400

    opp = Opportunity(
        name=data['name'],
        duration=data['duration'],
        start_date=data['start_date'],
        description=data['description'],
        skills=data['skills'],
        category=data['category'],
        future_opportunities=data['future_opportunities'],
        max_applicants=data.get('max_applicants'),
        admin_id=current_user.id
    )

    db.session.add(opp)
    db.session.commit()

    return jsonify({"message": "Created"}), 201


# ======================================================
# US-2.4 — VIEW SINGLE OPPORTUNITY
# ======================================================
@app.route('/api/opportunities/<int:id>', methods=['GET'])
@login_required
def view_one(id):
    opp = Opportunity.query.filter_by(id=id, admin_id=current_user.id).first()

    if not opp:
        return jsonify({"error": "Not found"}), 404

    return jsonify({
        "id": opp.id,
        "name": opp.name,
        "duration": opp.duration,
        "start_date": opp.start_date,
        "description": opp.description,
        "skills": opp.skills,
        "category": opp.category,
        "future_opportunities": opp.future_opportunities,
        "max_applicants": opp.max_applicants
    }), 200


# ======================================================
# US-2.5 — EDIT OPPORTUNITY
# ======================================================
@app.route('/api/opportunities/<int:id>', methods=['PUT'])
@login_required
def edit(id):
    opp = Opportunity.query.filter_by(id=id, admin_id=current_user.id).first()

    if not opp:
        return jsonify({"error": "Not found"}), 404

    data = request.get_json() or {}

    opp.name = data.get('name', opp.name)
    opp.duration = data.get('duration', opp.duration)
    opp.start_date = data.get('start_date', opp.start_date)
    opp.description = data.get('description', opp.description)
    opp.skills = data.get('skills', opp.skills)
    opp.category = data.get('category', opp.category)
    opp.future_opportunities = data.get('future_opportunities', opp.future_opportunities)
    opp.max_applicants = data.get('max_applicants', opp.max_applicants)

    db.session.commit()

    return jsonify({"message": "Updated"}), 200


# ======================================================
# US-2.6 — DELETE OPPORTUNITY
# ======================================================
@app.route('/api/opportunities/<int:id>', methods=['DELETE'])
@login_required
def delete(id):
    opp = Opportunity.query.filter_by(id=id, admin_id=current_user.id).first()

    if not opp:
        return jsonify({"error": "Not found"}), 404

    db.session.delete(opp)
    db.session.commit()

    return jsonify({"message": "Deleted"}), 200


# ======================================================
# HOME
# ======================================================
@app.route('/')
def home():
    return "API Running"


# ======================================================
# RUN
# ======================================================
if __name__ == '__main__':
    app.run(debug=True)