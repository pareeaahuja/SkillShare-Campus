"""Har subject ke liye 2 sample tutors. Sirf naya data add karta hai, kuch delete ya overwrite nahi."""
import secrets
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from models import *

NAMES = ["Ayesha Khan", "Hamza Ali", "Sana Sheikh", "Bilal Ahmed", "Mehak Kumari", "Usman Raza",
         "Hira Siddiqui", "Rohan Kumar", "Zainab Fatima", "Daniyal Hussain", "Kiran Lal", "Saad Qureshi"]
DEPARTMENTS = {"Calculus": "Mathematics", "Software Engineering": "Software Engineering"}


def add_sample_tutors():
    password = None
    for number, subject in enumerate(Subject.query.order_by(Subject.id).all()):
        for n in (0, 1):
            email = f"sample.tutor{subject.id}.{n + 1}@sample.local"
            user = User.query.filter_by(email=email).first()
            if not user:
                password = password or existing_password()
                name = NAMES[(number * 2 + n) % len(NAMES)]
                department = DEPARTMENTS.get(subject.name, "Computer Science")
                user = User(email=email, password_hash=generate_password_hash(password))
                user.profile = StudentProfile(full_name=name, department=department, semester=5 + n * 2)
                user.tutor = TutorProfile(
                    bio=f"Sample profile: I help students understand {subject.name} with simple examples.",
                    experience=f"{n + 1} year(s) of peer tutoring (sample data)",
                    level=("Advanced", "Expert")[n], fee=(0, 500)[n], status="approved")
                user.tutor.subjects.append(TutorSubject(subject=subject))
                db.session.add(user)
            # sample tutor ke paas hamesha kuch future slots hon
            tutor = user.tutor
            if tutor and not any(s.free for s in tutor.slots):
                for day in (2, 3, 4):
                    start = (datetime.now() + timedelta(days=day)).replace(hour=15 + n, minute=0, second=0, microsecond=0)
                    if not any(s.start == start for s in tutor.slots):
                        tutor.slots.append(Availability(start=start, end=start + timedelta(hours=1)))
    db.session.commit()


def existing_password():
    """Sample accounts ka random password; local file mein save hota hai."""
    try:
        return open("sample_tutors_login.txt").read().split("Password: ")[1].strip()
    except (OSError, IndexError):
        pw = secrets.token_urlsafe(9)
        with open("sample_tutors_login.txt", "w") as f:
            f.write(f"Emails: sample.tutor<subject number>.<1 or 2>@sample.local (e.g. sample.tutor1.1@sample.local)\nPassword: {pw}\n")
        return pw
