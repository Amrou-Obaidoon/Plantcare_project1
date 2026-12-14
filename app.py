"""AI-Based PlantCare Diagnosis System - Flask application.

Implements the functional requirements and use cases specified in Chapter 5 of
the CMPS 449 proposal: image upload, preprocessing, classification, result
display, treatment recommendations, PDF export, batch diagnosis, and the
administrator disease-database and statistics modules.
"""
from __future__ import annotations

import io
import json
import re
import secrets
import sqlite3
import threading
import time
import uuid
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from PIL import Image
from werkzeug.security import check_password_hash, generate_password_hash

import config
import database as db_layer
from classifier import ImageValidationError, classifier, prepare_image
from disease_data import GENERIC_ADVICE
from reports import generate_report

app = Flask(__name__)
app.config.from_object(config.Config)

_last_purge = 0.0


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def _device_label() -> str:
    agent = (request.user_agent.string or "").lower()
    if any(token in agent for token in ("iphone", "android", "mobile", "ipad")):
        return "Mobile device"
    return "Desktop browser"


def _resolve(path_value: str | None) -> Path | None:
    if not path_value:
        return None
    path = Path(path_value)
    return path if path.is_absolute() else config.BASE_DIR / path


def _relative(path: Path) -> str:
    try:
        return str(path.relative_to(config.BASE_DIR))
    except ValueError:
        return str(path)


def _validate_image(storage) -> tuple[bytes, str, Image.Image]:
    """Apply the upload rules of UC01 and return (bytes, format, image)."""
    if storage is None or not storage.filename:
        raise ImageValidationError("Please choose an image file to upload.")
    filename = storage.filename
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in config.ALLOWED_EXTENSIONS:
        raise ImageValidationError(
            f"Unsupported file format '.{extension or filename}'. Use JPEG, PNG or BMP."
        )
    data = storage.read()
    if not data:
        raise ImageValidationError("The selected file is empty.")
    if len(data) > config.MAX_IMAGE_BYTES:
        raise ImageValidationError("The file exceeds the 10 MB limit. Upload a smaller image.")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            image_format = probe.format
            probe.verify()
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception:
        raise ImageValidationError("The file is not a valid image or it is corrupted.") from None
    if image_format not in config.ALLOWED_FORMATS:
        raise ImageValidationError(f"Unsupported image encoding '{image_format}'. Use JPEG, PNG or BMP.")
    return data, image_format, image


def _pick_known_label(db, scores: dict[str, float]):
    """Return the highest-scoring class that still exists in the knowledge base."""
    for label, score in scores.items():
        normalized = str(label).strip().upper()
        disease = db_layer.get_disease_by_label(db, normalized)
        if disease is not None:
            return disease, score
    return None, 0.0


def run_diagnosis(storage, batch_id: str | None = None) -> int:
    """Execute UC01 -> UC03 for one upload and return the session id."""
    data, image_format, image = _validate_image(storage)

    token = uuid.uuid4().hex
    extension = "jpg" if image_format == "JPEG" else image_format.lower()
    upload_path = config.UPLOAD_DIR / f"{token}.{extension}"
    upload_path.write_bytes(data)

    array, resized = prepare_image(image)
    preprocessed_path = config.PREPROCESSED_DIR / f"{token}_224x224.png"
    resized.save(preprocessed_path, format="PNG")

    started = time.perf_counter()
    prediction = classifier.predict(array)
    elapsed_ms = max(1, int(round((time.perf_counter() - started) * 1000)))

    with db_layer.get_db() as db:
        disease, score = _pick_known_label(db, prediction.scores)
        if disease is None:
            raise ImageValidationError(
                "The classifier returned a condition that is not in the knowledge base. "
                "Ask the administrator to add it, then try again."
            )
        session_id = db_layer.create_session(
            db, _relative(upload_path), _device_label(), batch_id, session.get("user_id")
        )
        db_layer.create_plant_image(
            db,
            session_id=session_id,
            file_name=storage.filename or upload_path.name,
            file_format=image_format,
            preprocessed_path=_relative(preprocessed_path),
            size_bytes=len(data),
        )
        db_layer.create_result(
            db,
            session_id=session_id,
            disease_id=disease["DiseaseID"],
            disease_class=disease["ClassLabel"],
            confidence=score,
            engine=prediction.engine,
            processing_ms=elapsed_ms,
            top_scores=json.dumps(prediction.scores),
        )
    return session_id


def _can_view_owner(owner_id) -> bool:
    """The owner may open a diagnosis; the administrator may open all of them."""
    if session.get("admin_id"):
        return True
    return bool(session.get("user_id")) and owner_id == session.get("user_id")


def _owned_bundle(session_id: int, require_result: bool = False) -> dict:
    """Bundle for the owner or the admin. A stranger gets the same 404 as a missing id."""
    with db_layer.get_db() as db:
        bundle = db_layer.get_session_bundle(db, session_id)
    if bundle is None or not _can_view_owner(bundle["session"]["UserID"]):
        abort(404)
    if require_result and bundle["result"] is None:
        abort(404)
    return bundle


def user_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def user_or_admin_required(view):
    """Result pages serve their owner; the administrator may open any of them."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not (session.get("user_id") or session.get("admin_id")):
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            flash("Administrator sign-in is required for that page.", "warning")
            return redirect(url_for("admin_login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


@app.template_filter("pct")
def _pct(value) -> str:
    try:
        return f"{float(value) * 100:.1f}%"
    except (TypeError, ValueError):
        return "0.0%"


@app.template_filter("friendly_date")
def _friendly_date(value) -> str:
    if not value:
        return "-"
    try:
        return datetime.fromisoformat(str(value)).strftime("%d %b %Y, %H:%M")
    except ValueError:
        return str(value)


# --------------------------------------------------------------------------
# Startup / retention
# --------------------------------------------------------------------------
with app.app_context():
    db_layer.init_db()


@app.before_request
def _housekeeping():
    global _last_purge
    if time.time() - _last_purge > 900:
        _last_purge = time.time()
        db_layer.purge_expired_files()


@app.after_request
def _security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    return response


# --------------------------------------------------------------------------
# Accounts (plant owners)
# --------------------------------------------------------------------------
USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_]{3,30}")
USERNAME_ERROR = "Username must be 3 to 30 characters using letters, digits or underscore."
RESET_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
RESET_MINUTES = 30
RESET_ERROR = "That username or reset code is not valid, or the code has expired."
RESET_MAX_FAILURES = 5
RESET_LOCK_SECONDS = 5 * 60

# Failed code attempts per username, kept in memory. A restart clears them.
# Usernames are case-sensitive in the database, so "Alice" and "alice" are two
# accounts; the exact name is the key so one account can never block the other.
_reset_failures: dict[str, list[float]] = {}
_reset_lock = threading.Lock()


def _live_failures(username: str, now: float) -> list[float]:
    """Failures still inside the block window. Call with _reset_lock held."""
    return [
        stamp for stamp in _reset_failures.get(username, []) if now - stamp < RESET_LOCK_SECONDS
    ]


def _reset_blocked_for(username: str) -> int:
    """Seconds this username must wait before another code attempt (0 when allowed)."""
    now = time.time()
    with _reset_lock:
        stamps = _live_failures(username, now)
    if len(stamps) < RESET_MAX_FAILURES:
        return 0
    return max(1, int(stamps[-1] + RESET_LOCK_SECONDS - now))


def _record_reset_failure(username: str) -> None:
    now = time.time()
    with _reset_lock:
        stamps = _live_failures(username, now)
        stamps.append(now)
        _reset_failures[username] = stamps
        if len(_reset_failures) > 500:
            # Keep memory bounded: forget the usernames that failed longest ago.
            oldest = sorted(_reset_failures, key=lambda name: _reset_failures[name][-1])
            for name in oldest[: len(_reset_failures) - 500]:
                _reset_failures.pop(name, None)


def _clear_reset_failures(username: str) -> None:
    with _reset_lock:
        _reset_failures.pop(username, None)


def _new_reset_code() -> str:
    raw = "".join(secrets.choice(RESET_ALPHABET) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def _normalise_code(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", value or "").upper()


def _code_matches(user, code: str) -> bool:
    """True when the account has this unexpired reset code."""
    if user is None or not user["ResetCodeHash"] or not user["ResetExpires"]:
        return False
    if user["ResetExpires"] < db_layer.now_iso():
        return False
    return check_password_hash(user["ResetCodeHash"], _normalise_code(code))


def _safe_next(target: str | None) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("index")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("index"))
    errors: list[str] = []
    username = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if not USERNAME_PATTERN.fullmatch(username):
            errors.append(USERNAME_ERROR)
        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")
        if password != confirm:
            errors.append("The two passwords do not match.")
        if not errors:
            try:
                with db_layer.get_db() as db:
                    db_layer.create_user(db, username, generate_password_hash(password))
            except sqlite3.IntegrityError:
                errors.append("That username is already taken.")
            else:
                flash("Your account was created. Sign in to continue.", "success")
                return redirect(url_for("login"))
    return render_template("register.html", errors=errors, username=username)


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with db_layer.get_db() as db:
            user = db_layer.get_user_by_username(db, username)
        if user and check_password_hash(user["PasswordHash"], password):
            session["user_id"] = user["UserID"]
            session["user_username"] = user["Username"]
            flash(f"Signed in as {user['Username']}.", "success")
            return redirect(_safe_next(request.args.get("next")))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@app.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    if session.get("user_id"):
        return redirect(url_for("index"))
    errors: list[str] = []
    username = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        code = request.form.get("code", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        blocked = _reset_blocked_for(username)
        if blocked:
            errors.append(
                f"Too many wrong reset codes for '{username}'. Try again in "
                f"{(blocked + 59) // 60} minute(s)."
            )
        else:
            if len(password) < 8:
                errors.append("Password must be at least 8 characters long.")
            if password != confirm:
                errors.append("The two passwords do not match.")
            if not errors:
                with db_layer.get_db() as db:
                    user = db_layer.get_user_by_username(db, username)
                    # A used or replaced code fails here, so it cannot be redeemed twice.
                    changed = _code_matches(user, code) and db_layer.redeem_reset_code(
                        db, user, generate_password_hash(password)
                    )
                if changed:
                    _clear_reset_failures(username)
                    flash("Your password was changed. Sign in with the new one.", "success")
                    return redirect(url_for("login"))
                _record_reset_failure(username)
                errors.append(RESET_ERROR)
    return render_template("reset_password.html", errors=errors, username=username)


@app.route("/logout", methods=["POST", "GET"])
def logout():
    session.pop("user_id", None)
    session.pop("user_username", None)
    flash("You are signed out.", "success")
    return redirect(url_for("login"))


# --------------------------------------------------------------------------
# Plant owner routes (UC01, UC02, UC03, UC04, UC05, UC06)
# --------------------------------------------------------------------------
@app.route("/")
@user_required
def index():
    with db_layer.get_db() as db:
        disease_count = db.execute("SELECT COUNT(*) AS n FROM DiseaseCategory").fetchone()["n"]
        treatment_count = db.execute(
            "SELECT COUNT(*) AS n FROM TreatmentRecommendation"
        ).fetchone()["n"]
        diagnosis_count = db.execute("SELECT COUNT(*) AS n FROM DiagnosisResult").fetchone()["n"]
    return render_template(
        "index.html",
        engine=classifier.engine,
        image_size=f"{config.IMAGE_SIZE[0]}x{config.IMAGE_SIZE[1]}",
        max_batch=config.MAX_BATCH_FILES,
        disease_count=disease_count,
        treatment_count=treatment_count,
        diagnosis_count=diagnosis_count,
        retention_hours=config.UPLOAD_RETENTION_HOURS,
    )


@app.route("/diagnose", methods=["POST"])
@user_required
def diagnose():
    try:
        session_id = run_diagnosis(request.files.get("image"))
    except ImageValidationError as error:
        flash(str(error), "error")
        return redirect(url_for("index"))
    except Exception:
        app.logger.exception("Diagnosis failed")
        flash("The diagnosis could not be completed. Please try again.", "error")
        return redirect(url_for("index"))
    return redirect(url_for("diagnosis_result", session_id=session_id))


@app.route("/batch", methods=["POST"])
@user_required
def batch():
    files = [item for item in request.files.getlist("images") if item and item.filename]
    if not files:
        flash("Select at least one plant image for batch diagnosis.", "error")
        return redirect(url_for("index"))
    if len(files) > config.MAX_BATCH_FILES:
        flash(
            f"Batch limit is {config.MAX_BATCH_FILES} images per session. "
            f"You selected {len(files)}.",
            "error",
        )
        return redirect(url_for("index"))

    batch_id = uuid.uuid4().hex[:12]
    processed = []
    failures = []
    started = time.perf_counter()
    for storage in files:
        try:
            processed.append(run_diagnosis(storage, batch_id=batch_id))
        except ImageValidationError as error:
            failures.append({"name": storage.filename, "reason": str(error)})
        except Exception:
            app.logger.exception("Batch item failed: %s", storage.filename)
            failures.append(
                {"name": storage.filename, "reason": "Unexpected processing error."}
            )
    elapsed = time.perf_counter() - started

    if not processed:
        flash("None of the selected images could be processed.", "error")
        return redirect(url_for("index"))

    with db_layer.get_db() as db:
        bundles = db_layer.get_batch_bundles(db, batch_id)
    total = len(processed)
    return render_template(
        "batch.html",
        bundles=bundles,
        failures=failures,
        batch_id=batch_id,
        elapsed=elapsed,
        average=elapsed / total if total else 0.0,
        target=config.PERFORMANCE_TARGET_SECONDS,
        threshold=config.CONFIDENCE_THRESHOLD,
    )


def _diagnosis_rows(user_id=None):
    """Rows and total count for the diagnosis lists, for one user or for all."""
    with db_layer.get_db() as db:
        rows = db_layer.recent_diagnoses(db, user_id=user_id)
        if user_id is None:
            total = db.execute("SELECT COUNT(*) AS n FROM DiagnosisSession").fetchone()["n"]
        else:
            total = db.execute(
                "SELECT COUNT(*) AS n FROM DiagnosisSession WHERE UserID = ?", (user_id,)
            ).fetchone()["n"]
    return rows, total


@app.route("/my-diagnoses")
@user_required
def my_diagnoses():
    rows, total = _diagnosis_rows(session["user_id"])
    return render_template("my_diagnoses.html", rows=rows, total=total)


@app.route("/diagnosis/<int:session_id>")
@user_or_admin_required
def diagnosis_result(session_id: int):
    bundle = _owned_bundle(session_id)
    alternatives = []
    if bundle["result"] and bundle["result"]["TopScores"]:
        try:
            ranked = json.loads(bundle["result"]["TopScores"])
        except ValueError:
            ranked = {}
        with db_layer.get_db() as db:
            for label, score in ranked.items():
                if label == bundle["result"]["DiseaseClass"]:
                    continue
                disease = db_layer.get_disease_by_label(db, label)
                if disease is not None:
                    alternatives.append({"disease": disease, "score": score})
    return render_template(
        "result.html",
        bundle=bundle,
        alternatives=alternatives[:3],
        threshold=config.CONFIDENCE_THRESHOLD,
        generic_advice=GENERIC_ADVICE,
    )


@app.route("/diagnosis/<int:session_id>/report")
@user_or_admin_required
def download_report(session_id: int):
    bundle = _owned_bundle(session_id, require_result=True)

    filename = f"plantcare_diagnosis_report_{session_id}.pdf"
    output_path = config.REPORT_DIR / filename
    try:
        generate_report(bundle, output_path)
    except Exception:
        app.logger.exception("Report generation failed for session %s", session_id)
        flash("The PDF report could not be generated. Please try again.", "error")
        return redirect(url_for("diagnosis_result", session_id=session_id))

    with db_layer.get_db() as db:
        db_layer.save_report(db, session_id, _relative(output_path))
    return send_file(
        output_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@app.route("/image/<int:image_id>")
@user_or_admin_required
def plant_image(image_id: int):
    with db_layer.get_db() as db:
        row = db.execute(
            "SELECT pi.*, ds.UserID AS OwnerID FROM PlantImage pi"
            " LEFT JOIN DiagnosisSession ds ON ds.SessionID = pi.SessionID"
            " WHERE pi.ImageID = ?",
            (image_id,),
        ).fetchone()
    if row is None or not _can_view_owner(row["OwnerID"]):
        abort(404)
    path = _resolve(row["PreprocessedPath"])
    if path is None or not path.is_file():
        abort(404)
    return send_file(path, mimetype="image/png", max_age=0)


@app.route("/healthz")
def healthz():
    return {"status": "ok", "engine": classifier.engine}


# --------------------------------------------------------------------------
# Administrator routes (UC07, UC08)
# --------------------------------------------------------------------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        with db_layer.get_db() as db:
            admin = db.execute(
                "SELECT * FROM Administrator WHERE Username = ?", (username,)
            ).fetchone()
        if admin and check_password_hash(admin["PasswordHash"], password):
            session.clear()
            session["admin_id"] = admin["AdminID"]
            session["admin_username"] = admin["Username"]
            flash("Signed in as administrator.", "success")
            target = request.args.get("next") or url_for("admin_diseases")
            if not target.startswith("/"):
                target = url_for("admin_diseases")
            return redirect(target)
        flash("Invalid administrator username or password.", "error")
    return render_template("admin_login.html")


@app.route("/admin/logout", methods=["POST", "GET"])
def admin_logout():
    session.clear()
    flash("Signed out of the administrator console.", "success")
    return redirect(url_for("index"))


@app.route("/admin/diseases")
@admin_required
def admin_diseases():
    with db_layer.get_db() as db:
        diseases = db_layer.list_diseases(db)
        counts = {
            row["DiseaseID"]: row["n"]
            for row in db.execute(
                "SELECT DiseaseID, COUNT(*) AS n FROM TreatmentRecommendation GROUP BY DiseaseID"
            ).fetchall()
        }
        diagnoses = {
            row["DiseaseID"]: row["n"]
            for row in db.execute(
                "SELECT DiseaseID, COUNT(*) AS n FROM DiagnosisResult GROUP BY DiseaseID"
            ).fetchall()
        }
    return render_template(
        "admin_diseases.html", diseases=diseases, counts=counts, diagnoses=diagnoses
    )


@app.route("/admin/diseases/new", methods=["GET", "POST"])
@admin_required
def admin_disease_new():
    form_values = {"DiseaseName": "", "ClassLabel": "", "DiseaseType": "Fungal", "Description": "", "Severity": "Medium"}
    treatments = [{"TreatmentType": "", "Instructions": "", "PreventionAdvice": ""}]
    errors: list[str] = []
    if request.method == "POST":
        data, treatments, errors = _parse_disease_form(request.form)
        form_values = data
        if not errors:
            try:
                with db_layer.get_db() as db:
                    disease_id = db_layer.create_disease(db, data)
                    if treatments:
                        db_layer.replace_treatments(db, disease_id, treatments)
                flash(f"'{data['DiseaseName']}' was added to the knowledge base.", "success")
                return redirect(url_for("admin_diseases"))
            except sqlite3.IntegrityError:
                errors.append("A disease with that name or class label already exists.")
    return render_template(
        "admin_disease_form.html",
        form=form_values,
        treatments=treatments,
        errors=errors,
        mode="new",
    )


@app.route("/admin/diseases/<int:disease_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_disease_edit(disease_id: int):
    with db_layer.get_db() as db:
        disease = db_layer.get_disease(db, disease_id)
        if disease is None:
            abort(404)
        stored_treatments = db_layer.get_treatments(db, disease_id)

    form_values = dict(disease)
    treatments = [
        {
            "TreatmentType": row["TreatmentType"],
            "Instructions": row["Instructions"],
            "PreventionAdvice": row["PreventionAdvice"],
        }
        for row in stored_treatments
    ] or [{"TreatmentType": "", "Instructions": "", "PreventionAdvice": ""}]
    errors: list[str] = []

    if request.method == "POST":
        data, treatments, errors = _parse_disease_form(request.form)
        form_values = data
        if not errors:
            try:
                with db_layer.get_db() as db:
                    db_layer.update_disease(db, disease_id, data)
                    db_layer.replace_treatments(db, disease_id, treatments)
                flash(f"'{data['DiseaseName']}' was updated.", "success")
                return redirect(url_for("admin_diseases"))
            except sqlite3.IntegrityError:
                errors.append("A disease with that name or class label already exists.")
    return render_template(
        "admin_disease_form.html",
        form=form_values,
        treatments=treatments,
        errors=errors,
        mode="edit",
        disease=disease,
    )


@app.route("/admin/diseases/<int:disease_id>/delete", methods=["POST"])
@admin_required
def admin_disease_delete(disease_id: int):
    with db_layer.get_db() as db:
        disease = db_layer.get_disease(db, disease_id)
        if disease is None:
            abort(404)
        used = db.execute(
            "SELECT COUNT(*) AS n FROM DiagnosisResult WHERE DiseaseID = ?", (disease_id,)
        ).fetchone()["n"]
        if used:
            flash(
                f"'{disease['DiseaseName']}' cannot be deleted: {used} diagnosis "
                "record(s) reference it. Update the entry instead.",
                "error",
            )
            return redirect(url_for("admin_diseases"))
        db_layer.delete_disease(db, disease_id)
    flash(f"'{disease['DiseaseName']}' was removed from the knowledge base.", "success")
    return redirect(url_for("admin_diseases"))


@app.route("/admin/diagnoses")
@admin_required
def admin_diagnoses():
    rows, total = _diagnosis_rows()
    return render_template("admin_diagnoses.html", rows=rows, total=total)


@app.route("/admin/users")
@admin_required
def admin_users():
    with db_layer.get_db() as db:
        users = db_layer.list_users(db)
    return render_template("admin_users.html", users=users, minutes=RESET_MINUTES)


@app.route("/admin/users/<int:user_id>/reset-code", methods=["POST"])
@admin_required
def admin_user_reset_code(user_id: int):
    with db_layer.get_db() as db:
        user = db_layer.get_user(db, user_id)
        if user is None:
            abort(404)
        code = _new_reset_code()
        db_layer.set_reset_code(
            db, user_id, generate_password_hash(_normalise_code(code)), RESET_MINUTES
        )
    flash(
        f"Reset code for {user['Username']}: {code}. It works once, for {RESET_MINUTES} minutes.",
        "success",
    )
    return redirect(url_for("admin_users"))


@app.route("/admin/stats")
@admin_required
def admin_stats():
    with db_layer.get_db() as db:
        stats = db_layer.usage_statistics(db)
    peak = max([row["total"] for row in stats["distribution"]] + [1])
    daily_peak = max([row["total"] for row in stats["daily"]] + [1])
    return render_template(
        "admin_stats.html",
        stats=stats,
        peak=peak,
        daily_peak=daily_peak,
        model=classifier.info(),
        target=config.PERFORMANCE_TARGET_SECONDS,
        threshold=config.CONFIDENCE_THRESHOLD,
    )


# --------------------------------------------------------------------------
# Form parsing
# --------------------------------------------------------------------------
TYPES = ["Fungal", "Bacterial", "Viral", "Pest", "Nutrient Deficiency", "Environmental Stress", "Healthy"]
SEVERITIES = ["None", "Low", "Medium", "High"]


def _parse_disease_form(form):
    data = {
        "DiseaseName": form.get("DiseaseName", "").strip(),
        "ClassLabel": form.get("ClassLabel", "").strip().upper().replace(" ", "_"),
        "DiseaseType": form.get("DiseaseType", "").strip(),
        "Description": form.get("Description", "").strip(),
        "Severity": form.get("Severity", "").strip(),
    }
    errors: list[str] = []
    if len(data["DiseaseName"]) < 3:
        errors.append("Disease name must be at least 3 characters long.")
    if not re.fullmatch(r"[A-Z0-9_]{2,40}", data["ClassLabel"] or ""):
        errors.append(
            "Class label must be 2-40 characters using capital letters, digits or underscores."
        )
    if data["DiseaseType"] not in TYPES:
        errors.append("Select a valid disease type.")
    if data["Severity"] not in SEVERITIES:
        errors.append("Select a valid severity level.")
    if len(data["Description"]) < 20:
        errors.append("Description must be at least 20 characters long.")

    treatments = []
    types = form.getlist("TreatmentType")
    instructions = form.getlist("Instructions")
    prevention = form.getlist("PreventionAdvice")
    for treatment_type, instruction, advice in zip(types, instructions, prevention):
        treatment_type = treatment_type.strip()
        instruction = instruction.strip()
        advice = advice.strip()
        if not (treatment_type or instruction or advice):
            continue
        if not treatment_type or len(instruction) < 10 or len(advice) < 10:
            errors.append(
                "Each treatment row needs a type, instructions and prevention advice "
                "(at least 10 characters each)."
            )
            continue
        treatments.append(
            {
                "TreatmentType": treatment_type,
                "Instructions": instruction,
                "PreventionAdvice": advice,
            }
        )
    return data, treatments, errors


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="That page or diagnosis could not be found."), 404


@app.errorhandler(413)
def too_large(_error):
    return render_template(
        "error.html",
        code=413,
        message="The upload exceeds the 200 MB request limit. Send fewer or smaller images.",
    ), 413


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(__import__("os").environ.get("PORT", "3000")), debug=False)
