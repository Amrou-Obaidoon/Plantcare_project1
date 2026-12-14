"""Persistence layer implementing the proposal's entity-relationship model.

Entities: DiagnosisSession, PlantImage, DiagnosisResult, DiseaseCategory,
TreatmentRecommendation, DiagnosisReport, plus the administrator account
required by UC07 / UC08.
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

import config
from disease_data import DISEASE_CATEGORIES

SCHEMA = """
CREATE TABLE IF NOT EXISTS DiseaseCategory (
    DiseaseID    INTEGER PRIMARY KEY AUTOINCREMENT,
    DiseaseName  TEXT    NOT NULL UNIQUE,
    ClassLabel   TEXT    NOT NULL UNIQUE,
    DiseaseType  TEXT    NOT NULL,
    Description  TEXT    NOT NULL,
    Severity     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS TreatmentRecommendation (
    TreatmentID       INTEGER PRIMARY KEY AUTOINCREMENT,
    DiseaseID         INTEGER NOT NULL,
    TreatmentType     TEXT    NOT NULL,
    Instructions      TEXT    NOT NULL,
    PreventionAdvice  TEXT    NOT NULL,
    FOREIGN KEY (DiseaseID) REFERENCES DiseaseCategory (DiseaseID) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS DiagnosisSession (
    SessionID   INTEGER PRIMARY KEY AUTOINCREMENT,
    SessionDate TEXT    NOT NULL,
    ImagePath   TEXT,
    UserDevice  TEXT,
    BatchID     TEXT,
    UserID      INTEGER REFERENCES User (UserID)
);

CREATE TABLE IF NOT EXISTS PlantImage (
    ImageID          INTEGER PRIMARY KEY AUTOINCREMENT,
    SessionID        INTEGER NOT NULL,
    FileName         TEXT    NOT NULL,
    FileFormat       TEXT    NOT NULL,
    PreprocessedPath TEXT,
    UploadTimestamp  TEXT    NOT NULL,
    FileSizeBytes    INTEGER,
    FOREIGN KEY (SessionID) REFERENCES DiagnosisSession (SessionID) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS DiagnosisResult (
    ResultID        INTEGER PRIMARY KEY AUTOINCREMENT,
    SessionID       INTEGER NOT NULL,
    DiseaseID       INTEGER NOT NULL,
    DiseaseClass    TEXT    NOT NULL,
    ConfidenceScore REAL    NOT NULL,
    Engine          TEXT,
    ProcessingMs    INTEGER,
    TopScores       TEXT,
    ResultDate      TEXT,
    FOREIGN KEY (SessionID) REFERENCES DiagnosisSession (SessionID) ON DELETE CASCADE,
    FOREIGN KEY (DiseaseID) REFERENCES DiseaseCategory (DiseaseID)
);

CREATE TABLE IF NOT EXISTS DiagnosisReport (
    ReportID       INTEGER PRIMARY KEY AUTOINCREMENT,
    SessionID      INTEGER NOT NULL,
    GenerationDate TEXT    NOT NULL,
    FilePath       TEXT    NOT NULL,
    FOREIGN KEY (SessionID) REFERENCES DiagnosisSession (SessionID) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Administrator (
    AdminID       INTEGER PRIMARY KEY AUTOINCREMENT,
    Username      TEXT    NOT NULL UNIQUE,
    PasswordHash  TEXT    NOT NULL,
    CreatedAt     TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS User (
    UserID        INTEGER PRIMARY KEY AUTOINCREMENT,
    Username      TEXT    NOT NULL UNIQUE,
    PasswordHash  TEXT    NOT NULL,
    CreatedAt     TEXT    NOT NULL,
    ResetCodeHash TEXT,
    ResetExpires  TEXT
);

CREATE INDEX IF NOT EXISTS idx_session_batch ON DiagnosisSession (BatchID);
CREATE INDEX IF NOT EXISTS idx_result_session ON DiagnosisResult (SessionID);
CREATE INDEX IF NOT EXISTS idx_treatment_disease ON TreatmentRecommendation (DiseaseID);
"""


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(config.DATABASE_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def get_db():
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    config.INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    with get_db() as db:
        db.executescript(SCHEMA)
        migrate(db)
        seed_knowledge_base(db)
        seed_admin(db)


def migrate(db: sqlite3.Connection) -> None:
    """Add columns that older databases do not have yet."""
    columns = {row["name"] for row in db.execute("PRAGMA table_info(DiagnosisSession)")}
    if "UserID" not in columns:
        db.execute(
            "ALTER TABLE DiagnosisSession ADD COLUMN UserID INTEGER REFERENCES User (UserID)"
        )
    user_columns = {row["name"] for row in db.execute("PRAGMA table_info(User)")}
    for column in ("ResetCodeHash", "ResetExpires"):
        if column not in user_columns:
            db.execute(f"ALTER TABLE User ADD COLUMN {column} TEXT")


def seed_knowledge_base(db: sqlite3.Connection) -> None:
    """Populate the disease knowledge base once (FR7 seed data, UC05)."""
    existing = db.execute("SELECT COUNT(*) AS n FROM DiseaseCategory").fetchone()["n"]
    if existing:
        return
    for category in DISEASE_CATEGORIES:
        cursor = db.execute(
            "INSERT INTO DiseaseCategory (DiseaseName, ClassLabel, DiseaseType, Description, Severity)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                category["name"],
                category["label"],
                category["type"],
                category["description"],
                category["severity"],
            ),
        )
        disease_id = cursor.lastrowid
        for treatment in category["treatments"]:
            db.execute(
                "INSERT INTO TreatmentRecommendation"
                " (DiseaseID, TreatmentType, Instructions, PreventionAdvice)"
                " VALUES (?, ?, ?, ?)",
                (
                    disease_id,
                    treatment["type"],
                    treatment["instructions"],
                    treatment["prevention"],
                ),
            )


def seed_admin(db: sqlite3.Connection) -> None:
    existing = db.execute("SELECT COUNT(*) AS n FROM Administrator").fetchone()["n"]
    if existing:
        return
    db.execute(
        "INSERT INTO Administrator (Username, PasswordHash, CreatedAt) VALUES (?, ?, ?)",
        (
            config.ADMIN_USERNAME,
            generate_password_hash(config.ADMIN_PASSWORD),
            now_iso(),
        ),
    )


# --------------------------------------------------------------------------
# Plant owner accounts
# --------------------------------------------------------------------------
def create_user(db: sqlite3.Connection, username: str, password_hash: str) -> int:
    cursor = db.execute(
        "INSERT INTO User (Username, PasswordHash, CreatedAt) VALUES (?, ?, ?)",
        (username, password_hash, now_iso()),
    )
    return int(cursor.lastrowid)


def get_user_by_username(db: sqlite3.Connection, username: str):
    return db.execute("SELECT * FROM User WHERE Username = ?", (username,)).fetchone()


def get_user(db: sqlite3.Connection, user_id: int):
    return db.execute("SELECT * FROM User WHERE UserID = ?", (user_id,)).fetchone()


def list_users(db: sqlite3.Connection):
    return db.execute(
        "SELECT UserID, Username, CreatedAt, ResetExpires FROM User ORDER BY Username"
    ).fetchall()


def set_reset_code(
    db: sqlite3.Connection, user_id: int, code_hash: str, minutes: int = 30
) -> None:
    expires = (datetime.now() + timedelta(minutes=minutes)).isoformat(timespec="seconds")
    db.execute(
        "UPDATE User SET ResetCodeHash = ?, ResetExpires = ? WHERE UserID = ?",
        (code_hash, expires, user_id),
    )


def redeem_reset_code(db: sqlite3.Connection, user, password_hash: str) -> bool:
    """Set the new password only if the stored code is still the one that was checked.

    Returns False when another request used or replaced the code first.
    """
    cursor = db.execute(
        "UPDATE User SET PasswordHash = ?, ResetCodeHash = NULL, ResetExpires = NULL"
        " WHERE UserID = ? AND ResetCodeHash = ?",
        (password_hash, user["UserID"], user["ResetCodeHash"]),
    )
    return cursor.rowcount == 1


# --------------------------------------------------------------------------
# Disease knowledge base
# --------------------------------------------------------------------------
def list_diseases(db: sqlite3.Connection):
    return db.execute("SELECT * FROM DiseaseCategory ORDER BY DiseaseName").fetchall()


def get_disease(db: sqlite3.Connection, disease_id: int):
    return db.execute(
        "SELECT * FROM DiseaseCategory WHERE DiseaseID = ?", (disease_id,)
    ).fetchone()


def get_disease_by_label(db: sqlite3.Connection, label: str):
    return db.execute(
        "SELECT * FROM DiseaseCategory WHERE ClassLabel = ?", (label,)
    ).fetchone()


def get_treatments(db: sqlite3.Connection, disease_id: int):
    return db.execute(
        "SELECT * FROM TreatmentRecommendation WHERE DiseaseID = ? ORDER BY TreatmentID",
        (disease_id,),
    ).fetchall()


def treatments_by_disease(db: sqlite3.Connection):
    """Map DiseaseID -> list of treatment rows, for batch result tables."""
    rows = db.execute(
        "SELECT * FROM TreatmentRecommendation ORDER BY DiseaseID, TreatmentID"
    ).fetchall()
    grouped: dict[int, list] = {}
    for row in rows:
        grouped.setdefault(row["DiseaseID"], []).append(row)
    return grouped


def create_disease(db: sqlite3.Connection, data: dict) -> int:
    cursor = db.execute(
        "INSERT INTO DiseaseCategory (DiseaseName, ClassLabel, DiseaseType, Description, Severity)"
        " VALUES (?, ?, ?, ?, ?)",
        (
            data["DiseaseName"],
            data["ClassLabel"],
            data["DiseaseType"],
            data["Description"],
            data["Severity"],
        ),
    )
    return int(cursor.lastrowid)


def update_disease(db: sqlite3.Connection, disease_id: int, data: dict) -> None:
    db.execute(
        "UPDATE DiseaseCategory SET DiseaseName = ?, ClassLabel = ?, DiseaseType = ?,"
        " Description = ?, Severity = ? WHERE DiseaseID = ?",
        (
            data["DiseaseName"],
            data["ClassLabel"],
            data["DiseaseType"],
            data["Description"],
            data["Severity"],
            disease_id,
        ),
    )


def delete_disease(db: sqlite3.Connection, disease_id: int) -> None:
    db.execute("DELETE FROM DiseaseCategory WHERE DiseaseID = ?", (disease_id,))


def add_treatment(db: sqlite3.Connection, disease_id: int, data: dict) -> None:
    db.execute(
        "INSERT INTO TreatmentRecommendation"
        " (DiseaseID, TreatmentType, Instructions, PreventionAdvice) VALUES (?, ?, ?, ?)",
        (
            disease_id,
            data["TreatmentType"],
            data["Instructions"],
            data["PreventionAdvice"],
        ),
    )


def replace_treatments(db: sqlite3.Connection, disease_id: int, treatments: list) -> None:
    db.execute(
        "DELETE FROM TreatmentRecommendation WHERE DiseaseID = ?", (disease_id,)
    )
    for treatment in treatments:
        add_treatment(db, disease_id, treatment)


# --------------------------------------------------------------------------
# Diagnostic sessions
# --------------------------------------------------------------------------
def create_session(
    db: sqlite3.Connection, image_path: str, device: str, batch_id=None, user_id=None
) -> int:
    cursor = db.execute(
        "INSERT INTO DiagnosisSession (SessionDate, ImagePath, UserDevice, BatchID, UserID)"
        " VALUES (?, ?, ?, ?, ?)",
        (now_iso(), image_path, device, batch_id, user_id),
    )
    return int(cursor.lastrowid)


def create_plant_image(
    db: sqlite3.Connection,
    session_id: int,
    file_name: str,
    file_format: str,
    preprocessed_path: str,
    size_bytes: int,
) -> int:
    cursor = db.execute(
        "INSERT INTO PlantImage"
        " (SessionID, FileName, FileFormat, PreprocessedPath, UploadTimestamp, FileSizeBytes)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (session_id, file_name, file_format, preprocessed_path, now_iso(), size_bytes),
    )
    return int(cursor.lastrowid)


def create_result(
    db: sqlite3.Connection,
    session_id: int,
    disease_id: int,
    disease_class: str,
    confidence: float,
    engine: str,
    processing_ms: int,
    top_scores: str | None = None,
) -> int:
    cursor = db.execute(
        "INSERT INTO DiagnosisResult"
        " (SessionID, DiseaseID, DiseaseClass, ConfidenceScore, Engine, ProcessingMs, TopScores, ResultDate)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            session_id,
            disease_id,
            disease_class,
            confidence,
            engine,
            processing_ms,
            top_scores,
            now_iso(),
        ),
    )
    return int(cursor.lastrowid)


def get_session_bundle(db: sqlite3.Connection, session_id: int):
    """Return everything the result page and report need for one session."""
    session = db.execute(
        "SELECT * FROM DiagnosisSession WHERE SessionID = ?", (session_id,)
    ).fetchone()
    if session is None:
        return None
    image = db.execute(
        "SELECT * FROM PlantImage WHERE SessionID = ?", (session_id,)
    ).fetchone()
    result = db.execute(
        "SELECT * FROM DiagnosisResult WHERE SessionID = ? ORDER BY ResultID DESC LIMIT 1",
        (session_id,),
    ).fetchone()
    disease = get_disease(db, result["DiseaseID"]) if result else None
    treatments = get_treatments(db, disease["DiseaseID"]) if disease else []
    report = db.execute(
        "SELECT * FROM DiagnosisReport WHERE SessionID = ? ORDER BY ReportID DESC LIMIT 1",
        (session_id,),
    ).fetchone()
    return {
        "session": session,
        "image": image,
        "result": result,
        "disease": disease,
        "treatments": treatments,
        "report": report,
    }


def recent_diagnoses(db: sqlite3.Connection, limit: int = 50, user_id: int | None = None):
    """Newest diagnoses first, with owner, condition and time.

    Pass user_id to list one account's own diagnoses; leave it out for all of them.
    """
    where = " WHERE ds.UserID = ?" if user_id is not None else ""
    params = (user_id, limit) if user_id is not None else (limit,)
    return db.execute(
        "SELECT ds.SessionID, ds.SessionDate, u.Username AS Owner,"
        " dc.DiseaseName, dc.DiseaseType, dr.ConfidenceScore, dr.Engine"
        " FROM DiagnosisSession ds"
        " LEFT JOIN User u ON u.UserID = ds.UserID"
        " LEFT JOIN DiagnosisResult dr ON dr.ResultID = ("
        "   SELECT MAX(r2.ResultID) FROM DiagnosisResult r2 WHERE r2.SessionID = ds.SessionID)"
        " LEFT JOIN DiseaseCategory dc ON dc.DiseaseID = dr.DiseaseID"
        + where
        + " ORDER BY ds.SessionID DESC LIMIT ?",
        params,
    ).fetchall()


def get_batch_bundles(db: sqlite3.Connection, batch_id: str):
    sessions = db.execute(
        "SELECT * FROM DiagnosisSession WHERE BatchID = ? ORDER BY SessionID", (batch_id,)
    ).fetchall()
    return [get_session_bundle(db, session["SessionID"]) for session in sessions]


def save_report(db: sqlite3.Connection, session_id: int, file_path: str) -> None:
    existing = db.execute(
        "SELECT ReportID FROM DiagnosisReport WHERE SessionID = ?", (session_id,)
    ).fetchone()
    if existing:
        db.execute(
            "UPDATE DiagnosisReport SET GenerationDate = ?, FilePath = ? WHERE ReportID = ?",
            (now_iso(), file_path, existing["ReportID"]),
        )
        return
    db.execute(
        "INSERT INTO DiagnosisReport (SessionID, GenerationDate, FilePath) VALUES (?, ?, ?)",
        (session_id, now_iso(), file_path),
    )


# --------------------------------------------------------------------------
# Administrator statistics (UC08)
# --------------------------------------------------------------------------
def usage_statistics(db: sqlite3.Connection) -> dict:
    total = db.execute(
        "SELECT COUNT(*) AS n FROM DiagnosisResult"
    ).fetchone()["n"]
    today = datetime.now().date().isoformat()
    today_count = db.execute(
        "SELECT COUNT(*) AS n FROM DiagnosisResult WHERE substr(ResultDate, 1, 10) = ?",
        (today,),
    ).fetchone()["n"]
    average = db.execute(
        "SELECT AVG(ConfidenceScore) AS a, AVG(ProcessingMs) AS ms FROM DiagnosisResult"
    ).fetchone()
    low_confidence = db.execute(
        "SELECT COUNT(*) AS n FROM DiagnosisResult WHERE ConfidenceScore < ?",
        (config.CONFIDENCE_THRESHOLD,),
    ).fetchone()["n"]
    batches = db.execute(
        "SELECT COUNT(DISTINCT BatchID) AS n FROM DiagnosisSession WHERE BatchID IS NOT NULL"
    ).fetchone()["n"]
    reports = db.execute("SELECT COUNT(*) AS n FROM DiagnosisReport").fetchone()["n"]
    distribution = db.execute(
        "SELECT dc.DiseaseName, dc.DiseaseType, COUNT(dr.ResultID) AS total"
        " FROM DiseaseCategory dc"
        " LEFT JOIN DiagnosisResult dr ON dr.DiseaseID = dc.DiseaseID"
        " GROUP BY dc.DiseaseID ORDER BY total DESC, dc.DiseaseName"
    ).fetchall()
    recent = db.execute(
        "SELECT dr.ResultDate, dc.DiseaseName, dr.ConfidenceScore, dr.Engine"
        " FROM DiagnosisResult dr JOIN DiseaseCategory dc ON dc.DiseaseID = dr.DiseaseID"
        " ORDER BY dr.ResultID DESC LIMIT 10"
    ).fetchall()
    daily = db.execute(
        "SELECT substr(ResultDate, 1, 10) AS day, COUNT(*) AS total"
        " FROM DiagnosisResult WHERE ResultDate IS NOT NULL"
        " GROUP BY day ORDER BY day DESC LIMIT 14"
    ).fetchall()
    return {
        "total": total,
        "today": today_count,
        "low_confidence": low_confidence,
        "avg_confidence": average["a"] or 0.0,
        "avg_processing_ms": average["ms"] or 0,
        "batches": batches,
        "reports": reports,
        "distribution": distribution,
        "recent": recent,
        "daily": list(reversed(daily)),
    }


def purge_expired_files() -> int:
    """Delete uploads/preprocessed images older than the retention window.

    Implements the non-functional security requirement that plant images are
    handled locally and are not kept long term. Exported PDF reports are kept
    because the owner explicitly requests them.
    """
    cutoff = datetime.now() - timedelta(hours=config.UPLOAD_RETENTION_HOURS)
    removed = 0
    for directory in (config.UPLOAD_DIR, config.PREPROCESSED_DIR):
        if not directory.exists():
            continue
        for path in directory.iterdir():
            if not path.is_file():
                continue
            modified = datetime.fromtimestamp(path.stat().st_mtime)
            if modified < cutoff:
                try:
                    path.unlink()
                    removed += 1
                except OSError:
                    pass
    return removed
