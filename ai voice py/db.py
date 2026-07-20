"""
db.py
Database layer for the clinic voice agent.
Uses SQLite so the whole project runs with zero external services.
"""

import sqlite3
from datetime import datetime, timedelta
from contextlib import contextmanager

DB_PATH = "clinic.db"


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(reset: bool = False):
    """Create tables. If reset=True, wipe and reseed with demo data."""
    with get_conn() as conn:
        if reset:
            conn.execute("DROP TABLE IF EXISTS appointments")
            conn.execute("DROP TABLE IF EXISTS doctors")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS doctors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                specialty TEXT NOT NULL,
                work_start TEXT NOT NULL,   -- 'HH:MM' 24h
                work_end TEXT NOT NULL,     -- 'HH:MM' 24h
                slot_minutes INTEGER NOT NULL DEFAULT 30,
                off_days TEXT NOT NULL DEFAULT ''  -- comma list of weekday names, e.g. 'Sunday'
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doctor_id INTEGER NOT NULL REFERENCES doctors(id),
                patient_name TEXT NOT NULL,
                patient_phone TEXT,
                date TEXT NOT NULL,      -- 'YYYY-MM-DD'
                time TEXT NOT NULL,      -- 'HH:MM'
                status TEXT NOT NULL DEFAULT 'booked',  -- booked | cancelled
                created_at TEXT NOT NULL
            )
        """)

        # Seed demo doctors only if table is empty
        count = conn.execute("SELECT COUNT(*) AS c FROM doctors").fetchone()["c"]
        if count == 0:
            demo_doctors = [
                ("Dr. Anita Sharma", "General Physician", "09:00", "13:00", 20, "Sunday"),
                ("Dr. Rohan Mehta", "Dentist", "11:00", "17:00", 30, "Sunday"),
                ("Dr. Kavita Rao", "Pediatrician", "10:00", "14:00", 15, "Sunday,Wednesday"),
            ]
            conn.executemany(
                """INSERT INTO doctors (name, specialty, work_start, work_end, slot_minutes, off_days)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                demo_doctors,
            )


def list_doctors():
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM doctors ORDER BY name").fetchall()
        return [dict(r) for r in rows]


def find_doctor_by_name(name_fragment: str):
    """Fuzzy-ish lookup: case-insensitive substring match on name or specialty."""
    frag = f"%{name_fragment.lower()}%"
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM doctors
               WHERE lower(name) LIKE ? OR lower(specialty) LIKE ?""",
            (frag, frag),
        ).fetchall()
        return [dict(r) for r in rows]


def get_doctor(doctor_id: int):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
        return dict(row) if row else None


def get_booked_times(doctor_id: int, date_str: str):
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT time FROM appointments
               WHERE doctor_id = ? AND date = ? AND status = 'booked'""",
            (doctor_id, date_str),
        ).fetchall()
        return {r["time"] for r in rows}


def create_appointment(doctor_id: int, patient_name: str, date_str: str, time_str: str, phone: str = ""):
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO appointments (doctor_id, patient_name, patient_phone, date, time, status, created_at)
               VALUES (?, ?, ?, ?, ?, 'booked', ?)""",
            (doctor_id, patient_name, phone, date_str, time_str, datetime.now().isoformat(timespec="seconds")),
        )
        return cur.lastrowid


def cancel_appointment_by_id(appointment_id: int):
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE appointments SET status = 'cancelled' WHERE id = ? AND status = 'booked'",
            (appointment_id,),
        )
        return cur.rowcount > 0


def find_appointments(patient_name: str = None, date_str: str = None, doctor_id: int = None, status: str = "booked"):
    query = "SELECT a.*, d.name AS doctor_name FROM appointments a JOIN doctors d ON a.doctor_id = d.id WHERE 1=1"
    params = []
    if patient_name:
        query += " AND lower(a.patient_name) LIKE ?"
        params.append(f"%{patient_name.lower()}%")
    if date_str:
        query += " AND a.date = ?"
        params.append(date_str)
    if doctor_id:
        query += " AND a.doctor_id = ?"
        params.append(doctor_id)
    if status:
        query += " AND a.status = ?"
        params.append(status)
    query += " ORDER BY a.date, a.time"

    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
