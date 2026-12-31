import os, secrets, threading, webbrowser
from datetime import datetime, timedelta
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, abort, session
from flask_login import LoginManager, login_user, logout_user, login_required, current_user as me
from werkzeug.security import generate_password_hash, check_password_hash
from models import *
from admin_config import ADMINS
from sample_data import add_sample_tutors

if not os.path.exists(".env"):
    open(".env", "w").write(f"SECRET_KEY={secrets.token_hex(32)}\nDATABASE_URL=sqlite:///skillshare.db\n")
load_dotenv()
app = Flask(__name__)
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY"), SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL"))
db.init_app(app)
login = LoginManager(app)
login.login_view = "signin"

def admin_allowed(u):
    return bool(u.is_admin and u.email in ADMINS)

@login.user_loader
def load_user(i):
    u = db.session.get(User, int(i))
    if u and u.is_admin and not admin_allowed(u):
        return None
    return u

@app.before_request
def csrf():
    if request.method == "POST" and request.form.get("csrf") != session.get("csrf"):
        abort(400)
    session.setdefault("csrf", secrets.token_hex(16))

@app.context_processor
def common():
    n = Notification.query.filter_by(user_id=me.id, is_read=False).count() if me.is_authenticated else 0
    return dict(unread=n, now=datetime.now())

def admin_only(f):
    @wraps(f)
    @login_required
    def inner(*a, **k):
        if not admin_allowed(me): abort(403)
        return f(*a, **k)
    return inner

def notify(uid, text):
    db.session.add(Notification(user_id=uid, message=text))

def back(msg, endpoint="dashboard", **k):
    flash(msg)
    return redirect(url_for(endpoint, **k))

@app.route("/")
def home():
    return render_template("home.html", subjects=Subject.query.order_by(Subject.name).all())

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    f = request.form
    if request.method == "POST":
        email = f["email"].strip().lower()
        domain = os.getenv("UNIVERSITY_DOMAIN", "")
        if len(f["password"]) < 8: flash("Password must be at least 8 characters.")
        elif domain and not email.endswith("@" + domain): flash(f"Use your @{domain} email.")
        elif email in ADMINS or User.query.filter_by(email=email).first(): flash("This email is already registered.")
        elif not f["name"].strip() or f.get("semester", type=int) not in range(1, 9): flash("Check your name and semester.")
        else:
            u = User(email=email, password_hash=generate_password_hash(f["password"]))
            u.profile = StudentProfile(full_name=f["name"].strip(), department=f["department"].strip(), semester=int(f["semester"]))
            db.session.add(u); db.session.commit(); login_user(u)
            return back("Account created.")
    return render_template("auth.html", register=True)

@app.route("/login", methods=["GET", "POST"])
def signin():
    if request.method == "POST":
        u = User.query.filter_by(email=request.form["email"].strip().lower()).first()
        if u and u.active and (not u.is_admin or admin_allowed(u)) and check_password_hash(u.password_hash, request.form["password"]):
            login_user(u)
            return redirect(url_for("dashboard"))
        flash("Wrong email or password, or the account is disabled.")
    return render_template("auth.html", register=False)

@app.post("/logout")
def logout():
    logout_user()
    return redirect(url_for("home"))

@app.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():
    if me.is_admin: return redirect(url_for("admin"))
    if request.method == "POST":
        p, f = me.profile, request.form
        p.full_name, p.department, p.semester = f["name"], f["department"], int(f["semester"])
        db.session.commit()
        return back("Profile saved.")
    if me.tutor and me.tutor.status == "approved" and request.args.get("view") != "student":
        return redirect(url_for("tutor_dashboard"))
    mine = Booking.query.filter_by(learner_id=me.id).order_by(Booking.id.desc()).all()
    return render_template("dashboard.html", mine=mine)

@app.route("/tutor-dashboard")
@login_required
def tutor_dashboard():
    t = me.tutor
    if me.is_admin or not t or t.status != "approved": abort(403)
    asked = Booking.query.join(TutorSubject).filter(TutorSubject.tutor_id == t.id).order_by(Booking.id.desc()).all()
    return render_template("tutor_dashboard.html", t=t, asked=asked)

@app.route("/tutor", methods=["GET", "POST"])
@login_required
def tutor_setup():
    if me.is_admin: abort(403)
    f, t = request.form, me.tutor
    if request.method == "POST" and "start" in f:
        if not t or t.status != "approved": abort(403)
        start = datetime.fromisoformat(f["start"])
        end = start + timedelta(minutes=60)
        if start <= datetime.now() or any(s.start < end and start < s.end for s in t.slots):
            return back("Slot is in the past or overlaps another.", "tutor_setup")
        db.session.add(Availability(tutor=t, start=start, end=end)); db.session.commit()
        return back("Slot added.", "tutor_setup")
    if request.method == "POST":
        ids, fee = f.getlist("subjects", type=int), f.get("fee", 0, type=int)
        if not ids or fee < 0 or not f["bio"].strip():
            return back("Add a bio, at least one subject and a valid fee.", "tutor_setup")
        if not t:
            t = TutorProfile(user=me); db.session.add(t)
        elif t.status == "rejected":
            t.status = "pending"
        t.bio, t.experience, t.level, t.fee = f["bio"], f["experience"], f["level"], fee
        have = {x.subject_id for x in t.subjects}
        for i in ids:
            if i not in have: t.subjects.append(TutorSubject(subject_id=i))
        db.session.commit()
        return back("Saved. New applications wait for admin approval.", "tutor_setup")
    return render_template("tutor_setup.html", t=t, subjects=Subject.query.order_by(Subject.name).all())

@app.route("/tutors")
@login_required
def tutors():
    a = request.args
    found = []
    for t in TutorProfile.query.filter_by(status="approved").all():
        if (t.user.active and t.user_id != me.id
                and (not a.get("subject") or a.get("subject", type=int) in [x.subject_id for x in t.subjects])
                and a.get("department", "").lower() in t.user.profile.department.lower()
                and t.rating >= a.get("rating", 0, type=float)
                and (not a.get("price") or (t.fee == 0) == (a["price"] == "free"))):
            found.append(t)
    return render_template("tutors.html", tutors=found, subjects=Subject.query.order_by(Subject.name).all())

@app.route("/tutors/<int:tid>", methods=["GET", "POST"])
@login_required
def tutor(tid):
    t = db.get_or_404(TutorProfile, tid)
    if t.status != "approved": abort(404)
    if request.method == "POST":
        s = db.session.get(Availability, request.form.get("slot", 0, type=int), with_for_update=True)
        ts = db.session.get(TutorSubject, request.form.get("subject", 0, type=int))
        topic = request.form["topic"].strip()
        if me.is_admin or t.user_id == me.id or not s or not ts or s.tutor_id != tid or ts.tutor_id != tid or not s.free or not topic:
            return back("This booking is not possible. Choose another slot.", "tutor", tid=tid)
        clash = Booking.query.join(Availability).filter(Booking.learner_id == me.id, Booking.status.in_(["pending", "accepted"]),
                                                        Availability.start < s.end, Availability.end > s.start).first()
        if clash: return back("You already have a session at this time.", "tutor", tid=tid)
        db.session.add(Booking(learner_id=me.id, ts=ts, slot=s, topic=topic[:200]))
        notify(t.user_id, f"{me.name} requested a session.")
        db.session.commit()
        return back("Booking request sent.")
    return render_template("tutor.html", t=t)

@app.post("/booking/<int:bid>/<action>")
@login_required
def booking(bid, action):
    b = db.get_or_404(Booking, bid)
    is_tutor, is_learner = b.ts.tutor.user_id == me.id, b.learner_id == me.id
    if action == "accept" and is_tutor and b.status == "pending": b.status = "accepted"
    elif action == "reject" and is_tutor and b.status == "pending": b.status = "rejected"
    elif action == "complete" and is_tutor and b.status == "accepted" and datetime.now() >= b.slot.end: b.status = "completed"
    elif action == "cancel" and is_learner and (b.status == "pending" or b.status == "accepted" and b.slot.start - datetime.now() >= timedelta(hours=24)):
        b.status = "cancelled"
    elif action == "review" and is_learner and b.status == "completed" and not b.review:
        stars = request.form.get("rating", 0, type=int)
        if stars not in range(1, 6): abort(400)
        db.session.add(Review(booking=b, rating=stars, comment=request.form["comment"]))
        notify(b.ts.tutor.user_id, f"{me.name} reviewed your session.")
        db.session.commit()
        return back("Review saved.")
    else:
        return back("That action is not allowed now.")
    notify(b.learner_id if is_tutor else b.ts.tutor.user_id, f"Booking for {b.ts.subject.name} is now {b.status}.")
    db.session.commit()
    return back(f"Booking {b.status}.")

@app.route("/notifications")
@login_required
def notifications():
    items = Notification.query.filter_by(user_id=me.id).order_by(Notification.id.desc()).all()
    page = render_template("notifications.html", items=items)
    for n in items: n.is_read = True
    db.session.commit()
    return page

@app.route("/admin", methods=["GET", "POST"])
@admin_only
def admin():
    if request.method == "POST":
        f = request.form
        if f["do"] in ("approved", "rejected"):
            t = db.get_or_404(TutorProfile, int(f["id"])); t.status = f["do"]
            notify(t.user_id, f"Your tutor application was {t.status}.")
        elif f["do"] == "toggle":
            u = db.get_or_404(User, int(f["id"]))
            if not u.is_admin: u.active = not u.active
        elif f["do"] == "subject":
            name = f["name"].strip()
            if name and not Subject.query.filter_by(name=name).first(): db.session.add(Subject(name=name))
        db.session.commit()
        return back("Done.", "admin")
    return render_template("admin.html", users=User.query.filter_by(is_admin=False).all(),
        pending=TutorProfile.query.filter_by(status="pending").all(), subjects=Subject.query.all(),
        bookings=Booking.query.order_by(Booking.id.desc()).all(), reviews=Review.query.all(),
        approved=TutorProfile.query.filter_by(status="approved").count())

def setup():
    db.create_all()
    if not Subject.query.first():
        db.session.add_all(Subject(name=n) for n in ["Programming Fundamentals", "OOP", "Data Structures", "Database Systems", "Calculus", "Software Engineering"])
    for email, info in ADMINS.items():
        u = User.query.filter_by(email=email).first()
        if not u:
            db.session.add(User(email=email, password_hash=info["password_hash"], is_admin=True,
                                profile=StudentProfile(full_name=info["name"], department="Administration", semester=1)))
        elif not u.is_admin:
            print(f"WARNING: {email} is already a normal account, so it was not made admin.")
    db.session.commit()
    add_sample_tutors()

with app.app_context():
    setup()

if __name__ == "__main__":
    if not os.getenv("WERKZEUG_RUN_MAIN"):
        threading.Timer(2, webbrowser.open, ["http://127.0.0.1:5000"]).start()
    app.run(debug=True)
