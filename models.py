from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
db = SQLAlchemy()
C, I, S, FK = db.Column, db.Integer, db.String, db.ForeignKey
R = db.relationship

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = C(I, primary_key=True)
    email = C(S(120), unique=True, nullable=False)
    password_hash = C(S(256), nullable=False)
    is_admin = C(db.Boolean, default=False)
    active = C(db.Boolean, default=True)
    profile = R("StudentProfile", uselist=False, backref="user")
    tutor = R("TutorProfile", uselist=False, backref="user")
    @property
    def is_active(self): return self.active
    @property
    def name(self): return self.profile.full_name if self.profile else "Admin"

class StudentProfile(db.Model):
    id = C(I, primary_key=True)
    user_id = C(FK("users.id"), unique=True, nullable=False)
    full_name = C(S(100), nullable=False)
    department = C(S(80), nullable=False)
    semester = C(I, nullable=False)

class TutorProfile(db.Model):
    id = C(I, primary_key=True)
    user_id = C(FK("users.id"), unique=True, nullable=False)
    bio = C(db.Text, nullable=False)
    experience = C(db.Text)
    level = C(S(20))
    fee = C(I, default=0)
    status = C(S(10), default="pending")
    subjects = R("TutorSubject", backref="tutor")
    slots = R("Availability", backref="tutor", order_by="Availability.start")
    @property
    def reviews(self):
        return Review.query.join(Booking).join(TutorSubject).filter(TutorSubject.tutor_id == self.id).all()
    @property
    def rating(self):
        r = self.reviews
        return round(sum(x.rating for x in r) / len(r), 1) if r else 0

class Subject(db.Model):
    id = C(I, primary_key=True)
    name = C(S(80), unique=True, nullable=False)

class TutorSubject(db.Model):
    id = C(I, primary_key=True)
    tutor_id = C(FK("tutor_profile.id"), nullable=False)
    subject_id = C(FK("subject.id"), nullable=False)
    subject = R("Subject")
    __table_args__ = (db.UniqueConstraint("tutor_id", "subject_id"),)

class Availability(db.Model):
    id = C(I, primary_key=True)
    tutor_id = C(FK("tutor_profile.id"), nullable=False)
    start = C(db.DateTime, nullable=False)
    end = C(db.DateTime, nullable=False)
    bookings = R("Booking", backref="slot")
    @property
    def free(self):
        return self.start > datetime.now() and not any(b.status in ("pending", "accepted", "completed") for b in self.bookings)

class Booking(db.Model):
    id = C(I, primary_key=True)
    learner_id = C(FK("users.id"), nullable=False)
    tutor_subject_id = C(FK("tutor_subject.id"), nullable=False)
    availability_id = C(FK("availability.id"), nullable=False)
    topic = C(S(200), nullable=False)
    status = C(S(10), default="pending")
    learner = R("User")
    ts = R("TutorSubject")
    review = R("Review", uselist=False, backref="booking")

active = Booking.status.in_(["pending", "accepted", "completed"])
db.Index("one_active_booking", Booking.availability_id, unique=True, postgresql_where=active, sqlite_where=active)

class Review(db.Model):
    id = C(I, primary_key=True)
    booking_id = C(FK("booking.id"), unique=True, nullable=False)
    rating = C(I, db.CheckConstraint("rating BETWEEN 1 AND 5"), nullable=False)
    comment = C(db.Text)

class Notification(db.Model):
    id = C(I, primary_key=True)
    user_id = C(FK("users.id"), nullable=False)
    message = C(S(250), nullable=False)
    is_read = C(db.Boolean, default=False)
