import os
import sqlite3
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("CAMPUSCONNECT_DB_PATH", os.path.join(BASE_DIR, "campusconnect.db"))


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_campus_locations():
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT id, name, code, building, floor, category, directions FROM campus_locations ORDER BY code"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_location_by_code(code):
    if not code:
        return None
    conn = get_db_connection()
    row = conn.execute(
        "SELECT id, name, code, building, floor, category, directions FROM campus_locations WHERE code = ?",
        (code,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def find_faculty_in_text(text):
    """Match a registered faculty member mentioned in free text (case-insensitive)."""
    normalized = (text or "").lower().strip()
    if not normalized:
        return None
    conn = get_db_connection()
    rows = conn.execute(
        "SELECT faculty_id, full_name, department, designation FROM faculty ORDER BY full_name"
    ).fetchall()
    conn.close()

    for row in rows:
        full_name = row["full_name"].lower()
        # Strip common titles for spoken matching (e.g. "Priya Menon" matches "Dr. Priya Menon")
        clean_name = (
            full_name.replace("dr.", "")
            .replace("prof.", "")
            .replace("dr ", "")
            .replace("prof ", "")
            .strip()
        )
        name_parts = [p for p in clean_name.split() if len(p) >= 4]
        if full_name in normalized or (clean_name and clean_name in normalized):
            return dict(row)
        # Match distinctive first/last name pair or single surname when unambiguous
        if len(name_parts) >= 2 and all(part in normalized for part in name_parts):
            return dict(row)
    return None


def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            department TEXT NOT NULL,
            year TEXT NOT NULL,
            email TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active'
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS faculty (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            faculty_id TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            department TEXT NOT NULL,
            designation TEXT NOT NULL,
            email TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Active'
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS visitors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pass_code TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT DEFAULT '',
            purpose TEXT NOT NULL,
            host_name TEXT DEFAULT '',
            department TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'en',
            id_proof_type TEXT NOT NULL DEFAULT 'Government ID',
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS access_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            person_type TEXT NOT NULL,
            reference_id TEXT NOT NULL,
            full_name TEXT NOT NULL,
            department TEXT NOT NULL,
            purpose TEXT NOT NULL,
            action TEXT NOT NULL,
            status TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            notes TEXT DEFAULT ''
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS campus_locations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            code TEXT UNIQUE NOT NULL,
            building TEXT NOT NULL,
            floor TEXT NOT NULL,
            category TEXT NOT NULL,
            directions TEXT NOT NULL
        )
        """
    )

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS security_officers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS security_login_attempts (
            client TEXT NOT NULL,
            attempted_at REAL NOT NULL
        )
    """)

    # Seed sample students if empty
    if cursor.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 0:
        sample_students = [
            ("STU2026001", "Aarav Sharma", "Computer Science", "3rd Year", "aarav.sharma@campus.edu"),
            ("STU2026002", "Ananya Reddy", "Electronics & Communication", "2nd Year", "ananya.reddy@campus.edu"),
            ("STU2026003", "Rohan Verma", "Mechanical Engineering", "4th Year", "rohan.verma@campus.edu"),
            ("STU2026004", "Sneha Nair", "Information Technology", "1st Year", "sneha.nair@campus.edu"),
            ("STU2026005", "Karthik Rao", "Data Science", "3rd Year", "karthik.rao@campus.edu"),
        ]
        cursor.executemany(
            """
            INSERT INTO students (student_id, full_name, department, year, email)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_students,
        )

    # Seed sample faculty if empty
    if cursor.execute("SELECT COUNT(*) FROM faculty").fetchone()[0] == 0:
        sample_faculty = [
            ("FAC1001", "Dr. Priya Menon", "Computer Science", "Professor", "priya.menon@campus.edu"),
            ("FAC1002", "Prof. Rajesh Kumar", "Electronics & Communication", "Associate Professor", "rajesh.kumar@campus.edu"),
            ("FAC1003", "Dr. Lakshmi Narayanan", "Data Science", "Head of Department", "lakshmi.n@campus.edu"),
            ("FAC1004", "Prof. Vikram Desai", "Mechanical Engineering", "Assistant Professor", "vikram.desai@campus.edu"),
            ("FAC1005", "Dr. Meera Iyer", "Information Technology", "Professor", "meera.iyer@campus.edu"),
        ]
        cursor.executemany(
            """
            INSERT INTO faculty (faculty_id, full_name, department, designation, email)
            VALUES (?, ?, ?, ?, ?)
            """,
            sample_faculty,
        )

    # Seed sample campus locations if empty
    if cursor.execute("SELECT COUNT(*) FROM campus_locations").fetchone()[0] == 0:
        locations = [
            (
                "Main Admissions Office",
                "ADM-01",
                "Admin Block A",
                "Ground Floor",
                "Administration",
                "Walk straight 80m from Main Gate, turn right at the Central Courtyard fountain.",
            ),
            (
                "Computer Science & AI Lab",
                "CSE-204",
                "Tech Tower B",
                "2nd Floor",
                "Academic",
                "Proceed past Admin Block A to Tech Tower B. Take the central elevator to Floor 2.",
            ),
            (
                "Central Library",
                "LIB-00",
                "Knowledge Center",
                "Ground & 1st Floor",
                "Facility",
                "Located to the left of the Main Plaza, opposite the Student Cafeteria.",
            ),
            (
                "Faculty Seminar Hall",
                "SEM-102",
                "Academic Block C",
                "1st Floor",
                "Events",
                "Follow the shaded walkway east from Tech Tower B for 120m to Academic Block C.",
            ),
            (
                "Campus Auditorium",
                "AUD-01",
                "Cultural Wing",
                "Ground Floor",
                "Events",
                "Enter via Gate 1 and follow the blue signage toward the west side of the lawn.",
            ),
            (
                "Security Control Room",
                "SEC-01",
                "Main Gate Pavilion",
                "Ground Floor",
                "Security",
                "Immediately adjacent to the Main Entrance visitor check-in kiosk.",
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO campus_locations (name, code, building, floor, category, directions)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            locations,
        )

    # Seed sample visitors & logs for an informative initial Security Dashboard
    now = datetime.now()
    if cursor.execute("SELECT COUNT(*) FROM visitors").fetchone()[0] == 0:
        t1 = (now - timedelta(minutes=42)).strftime("%Y-%m-%d %H:%M:%S")
        t2 = (now - timedelta(minutes=18)).strftime("%Y-%m-%d %H:%M:%S")
        sample_visitors = [
            (
                "CC-V-1042",
                "Suresh Babu",
                "+91 98480 12345",
                "suresh.b@example.com",
                "Admissions Inquiry",
                "Admissions Officer",
                "Administration",
                "te",
                "Aadhaar Card",
                "Approved",
                t1,
            ),
            (
                "CC-V-1043",
                "Neha Kapoor",
                "+91 98765 43210",
                "neha.kapoor@example.com",
                "Guest Lecture",
                "Dr. Priya Menon",
                "Computer Science",
                "en",
                "Driver License",
                "Pending",
                t2,
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO visitors (
                pass_code, full_name, phone, email, purpose, host_name,
                department, language, id_proof_type, status, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sample_visitors,
        )

    if cursor.execute("SELECT COUNT(*) FROM access_logs").fetchone()[0] == 0:
        sample_logs = [
            (
                "Student",
                "STU2026001",
                "Aarav Sharma",
                "Computer Science",
                "Campus Entry",
                "Entry",
                "Checked In",
                (now - timedelta(hours=2, minutes=10)).strftime("%Y-%m-%d %H:%M:%S"),
                "Verified via Student ID",
            ),
            (
                "Faculty",
                "FAC1001",
                "Dr. Priya Menon",
                "Computer Science",
                "Faculty Check-in",
                "Entry",
                "Checked In",
                (now - timedelta(hours=1, minutes=35)).strftime("%Y-%m-%d %H:%M:%S"),
                "Verified via Faculty ID & Department",
            ),
            (
                "Visitor",
                "CC-V-1042",
                "Suresh Babu",
                "Administration",
                "Admissions Inquiry",
                "Entry",
                "Approved",
                (now - timedelta(minutes=42)).strftime("%Y-%m-%d %H:%M:%S"),
                "Language: Telugu (TE) • Pass issued",
            ),
            (
                "Visitor",
                "CC-V-1043",
                "Neha Kapoor",
                "Computer Science",
                "Guest Lecture",
                "Entry",
                "Pending",
                (now - timedelta(minutes=18)).strftime("%Y-%m-%d %H:%M:%S"),
                "Awaiting Security Approval",
            ),
        ]
        cursor.executemany(
            """
            INSERT INTO access_logs (
                person_type, reference_id, full_name, department,
                purpose, action, status, timestamp, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sample_logs,
        )

    conn.commit()
    conn.close()


def get_dashboard_stats():
    conn = get_db_connection()
    today_prefix = datetime.now().strftime("%Y-%m-%d")

    today_entries = conn.execute(
        "SELECT COUNT(*) FROM access_logs WHERE timestamp LIKE ? AND action = 'Entry' AND status = 'Checked In'",
        (f"{today_prefix}%",),
    ).fetchone()[0]

    pending_approvals = conn.execute(
        "SELECT COUNT(*) FROM visitors WHERE status = 'Pending'"
    ).fetchone()[0]

    active_visitors = conn.execute(
        "SELECT COUNT(*) FROM visitors WHERE status = 'Checked In'"
    ).fetchone()[0]

    total_registered = (
        conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        + conn.execute("SELECT COUNT(*) FROM faculty").fetchone()[0]
    )

    conn.close()
    return {
        "today_entries": today_entries,
        "pending_approvals": pending_approvals,
        "active_visitors": active_visitors,
        "total_registered": total_registered,
    }
