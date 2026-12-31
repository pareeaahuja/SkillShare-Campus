# SkillShare Campus

A peer tutoring website where university students find tutors, book sessions and review them. Students can also apply to teach.

## Features

**Students**
- Register and log in (optionally limited to a university email domain)
- Search tutors by subject, department, rating and price (free or paid)
- Book one-hour sessions from a tutor's free slots
- Cancel pending bookings, or accepted ones at least 24 hours before the session
- Rate and review completed sessions
- Receive in-app notifications

**Tutors**
- Apply with a bio, experience, level, subjects and fee
- Add one-hour availability slots after approval
- Accept, reject and complete session requests from the tutor dashboard

**Admins**
- Approve or reject tutor applications
- Enable or disable user accounts
- Add subjects
- View bookings and reviews

## Tech stack

- Python and Flask
- Flask-SQLAlchemy and Flask-Login
- SQLite by default (set `DATABASE_URL` to use another database)
- Jinja templates and Bootstrap 5

## Getting started

You need Python 3.9 or newer. Run these commands from the folder that contains `app.py`.

**Windows (PowerShell)**

```powershell
python -m venv venv
.\venv\Scripts\python -m pip install -r requirements.txt
.\venv\Scripts\python app.py
```

**macOS / Linux**

```bash
python3 -m venv venv
venv/bin/python -m pip install -r requirements.txt
venv/bin/python app.py
```

Then open http://127.0.0.1:5000.

The first run creates a `.env` file, the database and the default subjects.

## Configuration

Settings are read from `.env`:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Signs login sessions (generated automatically) |
| `DATABASE_URL` | Database connection (default: `sqlite:///skillshare.db`) |
| `UNIVERSITY_DOMAIN` | Optional. Only allow sign-ups with this email domain |

Admin accounts are defined in `admin_config.py`.

## Project structure

```
app.py             Routes and app setup
models.py          Database models
admin_config.py    Admin accounts
sample_data.py     Sample tutors
templates/         HTML pages
requirements.txt   Python packages
```

## Note

`app.py` runs Flask in debug mode, which is for local development only. Turn it off before deploying.
