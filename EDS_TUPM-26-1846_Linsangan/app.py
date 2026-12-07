"""Flask entry point for the AIM-03 motor thermal analytics application.

Continues the Lab Activity 10 app: same stack (Flask, Jinja2, Flask-WTF,
Flask-SQLAlchemy/SQLite, Flask-Login), with the student-list page replaced by a
protected research dashboard. Data analysis lives in the analysis/ package and
is kept separate from routing and authentication.
"""
import csv
import json
import os
import secrets
from urllib.parse import urlparse

from flask import (
    Flask, abort, flash, redirect, render_template, request,
    send_from_directory, url_for,
)
from flask_login import (
    LoginManager, current_user, login_required, login_user, logout_user,
)
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from forms import LoginForm, RegisterForm
from models import User, db

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
RAW_DATA = os.path.join(BASE_DIR, "data", "raw", "measures_v2.csv")
ALLOWED_OUTPUT_EXT = {".png", ".pdf", ".html", ".mp4", ".csv", ".json"}

PROJECT_TITLE = (
    "Thermal Behaviour of a Permanent-Magnet Synchronous Motor "
    "under Varying Load: A Statistical and Visual Analysis"
)
TOPIC_ID = "AIM-03"

app = Flask(__name__, instance_relative_config=True)
os.makedirs(app.instance_path, exist_ok=True)


def load_secret_key():
    """Secret key stays out of source control.

    Order: SECRET_KEY environment variable -> instance/secret.key (generated
    once on first run; instance/ is git-ignored).
    """
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    path = os.path.join(app.instance_path, "secret.key")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    key = secrets.token_hex(32)
    with open(path, "w", encoding="utf-8") as f:
        f.write(key)
    return key


app.config.update(
    SECRET_KEY=load_secret_key(),
    SQLALCHEMY_DATABASE_URI="sqlite:///" + os.path.join(app.instance_path, "app.db"),
    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 2,  # 2 hours
)

db.init_app(app)
csrf = CSRFProtect(app)  

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Sign in to open the research dashboard."
login_manager.login_message_category = "info"


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


@app.context_processor
def inject_project():
    return {"project_title": PROJECT_TITLE, "topic_id": TOPIC_ID}


def is_safe_next(target):
    """Only allow same-site relative redirects after sign-in."""
    if not target or not target.startswith("/") or target.startswith("//"):
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc


def list_outputs(subdir, exts):
    folder = os.path.join(OUTPUT_DIR, subdir)
    if not os.path.isdir(folder):
        return []
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(exts))


TABLE_DIR = os.path.join(OUTPUT_DIR, "tables")


def load_summary():
    """Results written by the pipeline (outputs/tables/summary.json), or None before the first run."""
    path = os.path.join(TABLE_DIR, "summary.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def read_table(name):
    """Small CSV from outputs/tables as {'header': [...], 'rows': [[...], ...]}, or None."""
    path = os.path.join(TABLE_DIR, name)
    if not os.path.exists(path):
        return None
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            rows = list(csv.reader(f))
    except OSError:
        return None
    return {"header": rows[0], "rows": rows[1:]} if rows else None


# ---------------------------------------------------------------- public pages
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/about")
def about():
    return render_template("about.html")


# ------------------------------------------------------------------ auth pages
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = RegisterForm()
    if form.validate_on_submit():
        user = User(
            email=form.email.data.strip().lower(),
            password=generate_password_hash(form.password.data),
        )
        db.session.add(user)
        try:
            db.session.commit()
        except IntegrityError:  # two sign-ups racing for the same email
            db.session.rollback()
            flash("That email is already registered. Sign in instead.", "error")
            return render_template("register.html", form=form), 409
        flash("Account created. Sign in to continue.", "success")
        return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data.strip().lower()).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            nxt = request.args.get("next")
            return redirect(nxt if is_safe_next(nxt) else url_for("dashboard"))
        flash("Email or password is incorrect.", "error")
    return render_template("login.html", form=form)


@app.route("/logout", methods=["POST"])  # POST + CSRF token: logout changes state
@login_required
def logout():
    logout_user()
    return redirect(url_for("signed_out"))


@app.route("/signed-out")
def signed_out():
    # Public on purpose: the session has already ended when this page shows.
    return render_template("signed_out.html")


# ------------------------------------------------------------ protected research
@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", summary=load_summary(), raw_present=os.path.exists(RAW_DATA))


@app.route("/dataset")
@login_required
def dataset():
    names = ["cleaning_summary", "stage_log", "cleaned_preview", "descriptive",
             "distribution", "outliers", "correlation", "group_comparison"]
    return render_template(
        "dataset.html",
        summary=load_summary(),
        tables={n: read_table(n + ".csv") for n in names},
        files=list_outputs("tables", (".csv", ".json")),
        raw_present=os.path.exists(RAW_DATA),
    )


@app.route("/run-analysis", methods=["POST"])
@login_required
def run_analysis():
    """Re-run the analysis pipeline (analysis/pipeline.py) and refresh outputs/."""
    try:
        from analysis import pipeline
    except ImportError as exc:
        flash(f"The analysis module could not be loaded: {exc}", "error")
        return redirect(url_for("dashboard"))
    try:
        result = pipeline.run_pipeline(RAW_DATA, OUTPUT_DIR)
    except FileNotFoundError as exc:
        flash(f"Dataset file not found: {exc}", "error")
    except KeyError as exc:
        flash(f"Required column missing from the dataset: {exc}", "error")
    except ValueError as exc:
        flash(f"The data could not be processed: {exc}", "error")
    else:
        flash(f"Analysis finished: {result['rows']['final_rows']:,} rows analysed in "
              f"{result['timing_seconds']['total']} s.", "success")
    return redirect(url_for("dashboard"))


@app.route("/outputs/<path:subpath>")
@login_required
def serve_output(subpath):
    """Research files are served only to signed-in users."""
    if os.path.splitext(subpath)[1].lower() not in ALLOWED_OUTPUT_EXT:
        abort(404)
    return send_from_directory(OUTPUT_DIR, subpath)


# -------------------------------------------------------------- error handling
def error_page(code, title, message):
    return render_template("error.html", code=code, title=title, message=message), code


@app.errorhandler(CSRFError)
def csrf_error(e):
    return error_page(
        400, "Form expired",
        "Your session timed out or the form token was missing. Go back, reload the page, and try again.",
    )


@app.errorhandler(404)
def not_found(e):
    return error_page(404, "Page not found", "That address does not match any page in this application.")


@app.errorhandler(500)
def server_error(e):
    db.session.rollback()
    return error_page(500, "Something went wrong", "The server hit an unexpected problem. Try again, or return to the home page.")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()  # creates an empty account database on first run
    app.run(debug=True)
