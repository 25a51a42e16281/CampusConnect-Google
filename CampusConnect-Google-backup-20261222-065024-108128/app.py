import io
import os
import random
from datetime import datetime
from urllib.parse import urljoin

import qrcode
import qrcode.image.svg
from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from gtts import gTTS

from database import (
    find_faculty_in_text,
    get_campus_locations,
    get_dashboard_stats,
    get_db_connection,
    get_location_by_code,
    init_db,
)

from security_access import configure_security, current_officer, officer_required, remember_visitor

app = Flask(__name__)
configure_security(app)

# Ensure SQLite database exists without modifying or resetting existing records
init_db()

DEPARTMENTS = [
    "Admissions Department",
    "Accounts Department",
    "Principal's Office",
    "Administration Office",
    "Computer Science",
    "Electronics & Communication",
    "Mechanical Engineering",
    "Information Technology",
    "Data Science",
    "Library & Knowledge Center",
    "Campus Events",
    "Administration",
]

# Maps configured campus departments ONLY to real codes stored in SQLite campus_locations.
# Departments without a dedicated map entry route visitors to SEC-01 (Main Gate Pavilion)
# without inventing building/floor/distance directions.
DEPARTMENT_DIRECTORY = {
    "Admissions Department": {"location_code": "ADM-01", "ask_host": False},
    "Accounts Department": {"location_code": None, "ask_host": False},
    "Principal's Office": {"location_code": None, "ask_host": True},
    "Administration Office": {"location_code": None, "ask_host": False},
    "Administration": {"location_code": "SEC-01", "ask_host": False},
    "Computer Science": {"location_code": "CSE-204", "ask_host": True},
    "Electronics & Communication": {"location_code": None, "ask_host": True},
    "Mechanical Engineering": {"location_code": None, "ask_host": True},
    "Information Technology": {"location_code": None, "ask_host": True},
    "Data Science": {"location_code": None, "ask_host": True},
    "Library & Knowledge Center": {"location_code": "LIB-00", "ask_host": False},
    "Campus Events": {"location_code": "AUD-01", "ask_host": False},
}

LANGUAGE_LABELS = {
    "en": "English",
    "te": "Telugu",
    "hi": "Hindi",
}


def generate_pass_code():
    conn = get_db_connection()
    try:
        while True:
            code = f"CC-V-{random.randint(2000, 9999)}"
            exists = conn.execute(
                "SELECT 1 FROM visitors WHERE pass_code = ?", (code,)
            ).fetchone()
            if not exists:
                return code
    finally:
        conn.close()


def build_navigation_guidance(department, language="en"):
    """Return written & spoken guidance strictly grounded in SQLite campus_locations."""
    dept_info = DEPARTMENT_DIRECTORY.get(department, {"location_code": None})
    loc_code = dept_info.get("location_code")
    loc = get_location_by_code(loc_code) if loc_code else None
    sec_loc = get_location_by_code("SEC-01")

    if loc:
        guidance = {
            "en": (
                f"Map location for {department}: {loc['name']} ({loc['code']}), "
                f"{loc['building']}, {loc['floor']}. Directions: {loc['directions']}"
            ),
            "te": (
                f"{department} కోసం క్యాంపస్ మ్యాప్ వివరాలు: {loc['name']} ({loc['code']}), "
                f"{loc['building']}, {loc['floor']}. దారి: {loc['directions']}"
            ),
            "hi": (
                f"{department} के लिए कैंपस मैप विवरण: {loc['name']} ({loc['code']}), "
                f"{loc['building']}, {loc['floor']}। दिशा: {loc['directions']}"
            ),
        }
        return {
            "has_dedicated_location": True,
            "code": loc["code"],
            "name": loc["name"],
            "building": loc["building"],
            "floor": loc["floor"],
            "directions": loc["directions"],
            "guidance_text": guidance.get(language, guidance["en"]),
        }

    # No dedicated entry in campus_locations -> do NOT invent real campus directions
    fallback_code = sec_loc["code"] if sec_loc else "SEC-01"
    fallback_name = sec_loc["name"] if sec_loc else "Security Control Room"
    fallback_building = sec_loc["building"] if sec_loc else "Main Gate Pavilion"
    fallback_floor = sec_loc["floor"] if sec_loc else "Ground Floor"
    fallback_dir = (
        sec_loc["directions"]
        if sec_loc
        else "Immediately adjacent to the Main Entrance visitor check-in kiosk."
    )
    guidance = {
        "en": (
            f"Exact room directions for {department} are not configured on the campus map yet. "
            f"After security approval, please ask at the {fallback_name} ({fallback_code}), "
            f"{fallback_building}, {fallback_floor}. {fallback_dir}"
        ),
        "te": (
            f"{department} కోసం ప్రత్యేక గది దారి వివరాలు క్యాంపస్ మ్యాప్‌లో ఇంకా నమోదు కాలేదు. "
            f"సెక్యూరిటీ ఆమోదం తర్వాత {fallback_building}, {fallback_floor} లోని "
            f"{fallback_name} ({fallback_code}) వద్ద అడగండి. {fallback_dir}"
        ),
        "hi": (
            f"{department} के लिए सटीक कमरे के दिशा-निर्देश अभी कैंपस मैप पर कॉन्फ़िगर नहीं हैं। "
            f"सुरक्षा स्वीकृति के बाद कृपया {fallback_building}, {fallback_floor} स्थित "
            f"{fallback_name} ({fallback_code}) से मार्ग पूछें। {fallback_dir}"
        ),
    }
    return {
        "has_dedicated_location": False,
        "code": fallback_code,
        "name": fallback_name,
        "building": fallback_building,
        "floor": fallback_floor,
        "directions": fallback_dir,
        "guidance_text": guidance.get(language, guidance["en"]),
    }


def classify_purpose_and_department(purpose_text, language="en", host_text=""):
    """Identify the configured department using visitor purpose & optional host name."""
    purpose_lower = (purpose_text or "").lower().strip()
    combined = f"{purpose_text or ''} {host_text or ''}".lower().strip()
    matched_faculty = find_faculty_in_text(combined)

    def has_any(keywords):
        return any(k in purpose_lower for k in keywords) or any(k in combined for k in keywords)

    department = "Administration Office"
    ask_host = False
    suggested_purpose = (purpose_text or "").strip()

    # 1. Exact faculty match from SQLite takes priority for faculty visits
    if matched_faculty and not any(
        k in purpose_lower for k in ["fee", "fees", "admission", "certificate", "principal"]
    ):
        department = matched_faculty["department"]
        ask_host = True
        if not suggested_purpose:
            suggested_purpose = "Faculty Meeting"
    # 2. College fee payment -> Accounts Department
    elif has_any([
        "fee", "fees", "payment", "pay", "tuition", "challan", "accounts", "account", "scholarship", "receipt",
        "ఫీజు", "ఫీజులు", "చెల్లింపు", "అకౌంట్స్", "ఫీ",
        "फीस", "शुल्क", "भुगतान", "अकाउंट्स", "खाता",
    ]):
        department = "Accounts Department"
        ask_host = False
        if not suggested_purpose:
            suggested_purpose = "College Fee Payment"
    # 3. Admission enquiry -> Admissions Department
    elif has_any([
        "admission", "admissions", "enroll", "enrol", "join", "seat", "counselling", "counseling", "prospectus", "enquiry", "inquiry",
        "అడ్మిషన్", "అడ్మిషన్లు", "చేరిక", "ప్రవేశం",
        "प्रवेश", "एडमिशन", "दाखिला", "पूछताछ",
    ]):
        department = "Admissions Department"
        ask_host = False
        if not suggested_purpose:
            suggested_purpose = "Admission Enquiry"
    # 4. Principal meeting -> Principal's Office
    elif has_any([
        "principal", "director", "dean",
        "ప్రిన్సిపాల్", "ప్రిన్సిపల్",
        "प्रिंसिपल", "प्राचार्य", "प्रधानाचार्य",
    ]):
        department = "Principal's Office"
        ask_host = True
        if not suggested_purpose:
            suggested_purpose = "Principal Meeting"
    # 5. Certificate collection -> Administration Office
    elif has_any([
        "certificate", "bonafide", "transcript", "memo", "transfer certificate", "tc", "migration", "marksheet", "document", "attestation", "office",
        "సర్టిఫికెట్", "సర్టిఫికేట్", "బోనఫైడ్", "మార్క్‌షీట్", "మెమో", "ఆఫీస్",
        "प्रमाणपत्र", "सर्टिफिकेट", "मार्कशीट", "बोनाफाइड", "दस्तावेज़", "दस्तावेज", "कार्यालय",
    ]):
        department = "Administration Office"
        ask_host = False
        if not suggested_purpose:
            suggested_purpose = "Certificate Collection"
    # 6. Library -> Library & Knowledge Center
    elif has_any([
        "library", "book", "books", "reading", "journal",
        "లైబ్రరీ", "గ్రంథాలయం", "పుస్తకం", "పుస్తకాలు",
        "लाइब्रेरी", "पुस्तकालय", "किताब", "पुस्तक",
    ]):
        department = "Library & Knowledge Center"
        ask_host = False
        if not suggested_purpose:
            suggested_purpose = "Library Visit"
    # 7. Events / Seminar / Auditorium -> Campus Events
    elif has_any([
        "event", "seminar", "workshop", "conference", "auditorium", "cultural", "guest lecture", "function", "program",
        "సెమినార్", "ఆడిటోరియం", "కార్యక్రమం", "ఈవెంట్", "వర్క్‌షాప్",
        "सेमिनार", "ऑडिटोरियम", "कार्यक्रम", "इवेंट", "कार्यशाला",
    ]):
        department = "Campus Events"
        ask_host = True
        if not suggested_purpose:
            suggested_purpose = "Campus Event / Seminar"
    # 8. Delivery / Courier -> Administration (SEC-01 gate check-in)
    elif has_any([
        "delivery", "deliver", "parcel", "package", "courier", "amazon", "flipkart", "vendor",
        "డెలివరీ", "కొరియర్", "పార్సెల్",
        "डिलीवरी", "कूरियर", "पार्सल", "सामान",
    ]):
        department = "Administration"
        ask_host = False
        if not suggested_purpose:
            suggested_purpose = "Package Delivery"
    # 9. Academic departments / Faculty meeting
    elif has_any(["computer science", "cse", "ai lab", "కంప్యూటర్ సైన్స్", "कंप्यूटर साइंस"]):
        department = "Computer Science"
        ask_host = True
    elif has_any(["electronics", "ece", "communication", "ఎలక్ట్రానిక్స్", "इलेक्ट्रॉनिक्स"]):
        department = "Electronics & Communication"
        ask_host = True
    elif has_any(["mechanical", "mech", "మెకానికల్", "मैकेनिकल"]):
        department = "Mechanical Engineering"
        ask_host = True
    elif has_any(["information technology", "it department", "ఇన్ఫర్మేషన్ టెక్నాలజీ", "इन्फॉर्मेशन टेक्नोलॉजी"]):
        department = "Information Technology"
        ask_host = True
    elif has_any(["data science", "డేటా సైన్స్", "डेटा साइंस"]):
        department = "Data Science"
        ask_host = True
    elif has_any([
        "faculty", "professor", "teacher", "hod", "sir", "madam", "mam", "meet", "meeting", "lecture", "staff",
        "ఫ్యాకల్టీ", "ప్రొఫెసర్", "టీచర్", "సార్", "మేడం", "కలవాలి", "మీటింగ్", "సమావేశం",
        "फैकल्टी", "प्रोफेसर", "शिक्षक", "सर", "मैडम", "मिलना", "मीटिंग", "बैठक",
    ]):
        department = "Computer Science"
        ask_host = True
        if not suggested_purpose:
            suggested_purpose = "Faculty Meeting"
    else:
        department = "Administration Office"
        ask_host = True

    navigation = build_navigation_guidance(department, language)
    return {
        "department": department,
        "suggested_purpose": suggested_purpose,
        "ask_host": ask_host,
        "matched_faculty": matched_faculty,
        "navigation": navigation,
    }


def save_visitor_record(
    full_name,
    phone,
    purpose,
    department,
    email="",
    host_name="",
    language="en",
    id_proof_type="Government ID",
):
    if language not in LANGUAGE_LABELS:
        language = "en"
    pass_code = generate_pass_code()
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO visitors (
            pass_code, full_name, phone, email, purpose, host_name,
            department, language, id_proof_type, status, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
        """,
        (
            pass_code,
            full_name,
            phone,
            email,
            purpose,
            host_name,
            department,
            language,
            id_proof_type,
            timestamp,
        ),
    )
    conn.execute(
        """
        INSERT INTO access_logs (
            person_type, reference_id, full_name, department,
            purpose, action, status, timestamp, notes
        )
        VALUES (?, ?, ?, ?, ?, 'Entry', 'Pending', ?, ?)
        """,
        (
            "Visitor",
            pass_code,
            full_name,
            department,
            purpose,
            timestamp,
            f"Language: {LANGUAGE_LABELS[language]} • Awaiting Security Approval",
        ),
    )
    conn.commit()
    conn.close()

    remember_visitor(pass_code)
    navigation = build_navigation_guidance(department, language)
    return {
        "status_url": url_for("visitor_status_page", pass_code=pass_code),
        "status_api_url": url_for("visitor_status_api", pass_code=pass_code),
        "pass_code": pass_code,
        "full_name": full_name,
        "phone": phone,
        "purpose": purpose,
        "host_name": host_name or "Front Desk / Reception",
        "department": department,
        "language": language,
        "language_label": LANGUAGE_LABELS[language],
        "id_proof_type": id_proof_type,
        "status": "PENDING",
        "db_status": "Pending",
        "created_at": timestamp,
        "navigation": navigation,
    }


def build_ai_reply(message, language="en"):
    """Grounded multilingual AI reply using the configured department directory & SQLite map."""
    text = (message or "").strip()
    if not text:
        greetings = {
            "en": "Welcome to CampusConnect AI! Press 'Start Voice Conversation' or tell me your purpose of visit (e.g., fee payment, admission enquiry, principal meeting, faculty meeting, or certificate collection).",
            "te": "CampusConnect AI కి స్వాగతం! 'Start Voice Conversation' నొక్కండి లేదా మీ రాక ఉద్దేశం చెప్పండి (ఉదా: ఫీజు చెల్లింపు, అడ్మిషన్, ప్రిన్సిపాల్ మీటింగ్, ఫ్యాకల్టీ మీటింగ్, సర్టిఫికెట్).",
            "hi": "CampusConnect AI में आपका स्वागत है! 'Start Voice Conversation' दबाएँ या आने का उद्देश्य बताएँ (जैसे फीस भुगतान, प्रवेश पूछताछ, प्रिंसिपल मीटिंग, फैकल्टी मीटिंग, या प्रमाणपत्र)।",
        }
        return {
            "reply": greetings.get(language, greetings["en"]),
            "language": language,
            "suggested_department": "",
            "suggested_purpose": "",
            "navigation": None,
        }

    analysis = classify_purpose_and_department(text, language=language)
    dept = analysis["department"]
    nav = analysis["navigation"]

    if analysis["matched_faculty"]:
        fac = analysis["matched_faculty"]
        templates = {
            "en": f"Matched faculty: {fac['full_name']} ({fac['designation']}, {dept}). {nav['guidance_text']}",
            "te": f"ఫ్యాకల్టీ వివరాలు దొరికాయి: {fac['full_name']} ({fac['designation']}, {dept}). {nav['guidance_text']}",
            "hi": f"फैकल्टी मिली: {fac['full_name']} ({fac['designation']}, {dept})। {nav['guidance_text']}",
        }
    else:
        templates = {
            "en": f"Recommended department: {dept}. {nav['guidance_text']}",
            "te": f"సూచించిన విభాగం: {dept}. {nav['guidance_text']}",
            "hi": f"सुझाया गया विभाग: {dept}। {nav['guidance_text']}",
        }

    return {
        "reply": templates.get(language, templates["en"]),
        "language": language,
        "suggested_department": dept,
        "suggested_purpose": analysis["suggested_purpose"],
        "ask_host": analysis["ask_host"],
        "matched_faculty": analysis["matched_faculty"],
        "navigation": nav,
    }


@app.route("/")
def index():
    stats = get_dashboard_stats()
    return render_template("index.html", stats=stats)


@app.route("/student", methods=["GET", "POST"])
def student_checkin():
    conn = get_db_connection()
    students = conn.execute(
        "SELECT student_id, full_name, department, year FROM students ORDER BY student_id"
    ).fetchall()
    result = None

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        student_id = request.form.get("student_id", "").strip().upper()
        action = request.form.get("action", "Entry").strip()
        if action not in ("Entry", "Exit"):
            action = "Entry"

        if not full_name or not student_id:
            flash("Please enter both your registered student name and student ID.", "error")
        else:
            record = conn.execute(
                """
                SELECT * FROM students
                WHERE UPPER(student_id) = ? AND LOWER(full_name) = LOWER(?)
                """,
                (student_id, full_name),
            ).fetchone()

            if record is None:
                flash(
                    "No matching student record found. Please verify your name and ID (see sample records below).",
                    "error",
                )
            else:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                status_label = "Checked In" if action == "Entry" else "Checked Out"
                conn.execute(
                    """
                    INSERT INTO access_logs (
                        person_type, reference_id, full_name, department,
                        purpose, action, status, timestamp, notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "Student",
                        record["student_id"],
                        record["full_name"],
                        record["department"],
                        f"Student {action}",
                        action,
                        status_label,
                        timestamp,
                        f"{record['year']} • Verified via Student Portal",
                    ),
                )
                conn.commit()
                result = {
                    "student_id": record["student_id"],
                    "full_name": record["full_name"],
                    "department": record["department"],
                    "year": record["year"],
                    "action": action,
                    "status": status_label,
                    "timestamp": timestamp,
                }
                flash(
                    f"Student {action} recorded successfully for {record['full_name']}.",
                    "success",
                )

    conn.close()
    return render_template("student.html", students=students, result=result)


@app.route("/faculty", methods=["GET", "POST"])
def faculty_checkin():
    conn = get_db_connection()
    faculty_list = conn.execute(
        "SELECT faculty_id, full_name, department, designation FROM faculty ORDER BY faculty_id"
    ).fetchall()
    result = None

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        faculty_id = request.form.get("faculty_id", "").strip().upper()
        department = request.form.get("department", "").strip()
        action = request.form.get("action", "Entry").strip()
        if action not in ("Entry", "Exit"):
            action = "Entry"

        if not full_name or not faculty_id or not department:
            flash("Please provide your name, faculty ID, and department.", "error")
        else:
            record = conn.execute(
                """
                SELECT * FROM faculty
                WHERE UPPER(faculty_id) = ?
                  AND LOWER(full_name) = LOWER(?)
                  AND LOWER(department) = LOWER(?)
                """,
                (faculty_id, full_name, department),
            ).fetchone()

            if record is None:
                flash(
                    "No matching faculty record found. Please check your name, ID, and department.",
                    "error",
                )
            else:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                status_label = "Checked In" if action == "Entry" else "Checked Out"
                conn.execute(
                    """
                    INSERT INTO access_logs (
                        person_type, reference_id, full_name, department,
                        purpose, action, status, timestamp, notes
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "Faculty",
                        record["faculty_id"],
                        record["full_name"],
                        record["department"],
                        f"Faculty {action}",
                        action,
                        status_label,
                        timestamp,
                        f"{record['designation']} • Verified via Faculty Portal",
                    ),
                )
                conn.commit()
                result = {
                    "faculty_id": record["faculty_id"],
                    "full_name": record["full_name"],
                    "department": record["department"],
                    "designation": record["designation"],
                    "action": action,
                    "status": status_label,
                    "timestamp": timestamp,
                }
                flash(
                    f"Faculty {action} recorded successfully for {record['full_name']}.",
                    "success",
                )

    conn.close()
    return render_template(
        "faculty.html",
        faculty_list=faculty_list,
        departments=DEPARTMENTS,
        result=result,
    )


@app.route("/visitor", methods=["GET", "POST"])
def visitor_registration():
    result = None

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        purpose = request.form.get("purpose", "").strip()
        host_name = request.form.get("host_name", "").strip()
        department = request.form.get("department", "").strip()
        language = request.form.get("language", "en").strip().lower()
        id_proof_type = request.form.get("id_proof_type", "Government ID").strip()

        if language not in LANGUAGE_LABELS:
            language = "en"

        if not full_name or not phone or not purpose or not department:
            flash("Please fill in all required visitor registration fields.", "error")
        else:
            result = save_visitor_record(
                full_name=full_name,
                phone=phone,
                email=email,
                purpose=purpose,
                host_name=host_name,
                department=department,
                language=language,
                id_proof_type=id_proof_type,
            )
            flash(
                f"Visitor registration submitted! Your pass code is {result['pass_code']} (Status: PENDING).",
                "success",
            )

    return render_template("visitor.html", departments=DEPARTMENTS, result=result)


@app.route("/api/assistant", methods=["POST"])
def assistant_api():
    payload = request.get_json(silent=True) or {}
    message = payload.get("message", "")
    language = payload.get("language", "en")
    if language not in LANGUAGE_LABELS:
        language = "en"
    return jsonify(build_ai_reply(message, language))


@app.route("/api/assistant/analyze", methods=["POST"])
def assistant_analyze_api():
    payload = request.get_json(silent=True) or {}
    purpose = payload.get("purpose", "")
    host_name = payload.get("host_name", "")
    department_override = str(payload.get("department", "")).strip()
    language = payload.get("language", "en")
    if language not in LANGUAGE_LABELS:
        language = "en"

    result = classify_purpose_and_department(purpose, language=language, host_text=host_name)
    if department_override and department_override in DEPARTMENTS and not host_name:
        result["department"] = department_override
        result["navigation"] = build_navigation_guidance(department_override, language)
    return jsonify(result)


@app.route("/api/campus-directory")
def campus_directory_api():
    conn = get_db_connection()
    faculty_rows = conn.execute(
        "SELECT full_name, department, designation FROM faculty ORDER BY full_name"
    ).fetchall()
    conn.close()
    return jsonify(
        {
            "departments": DEPARTMENTS,
            "locations": get_campus_locations(),
            "faculty": [dict(r) for r in faculty_rows],
        }
    )


@app.route("/api/visitor/register", methods=["POST"])
def api_visitor_register():
    payload = request.get_json(silent=True) or {}
    full_name = str(payload.get("full_name", "")).strip()
    phone = str(payload.get("phone", "")).strip()
    email = str(payload.get("email", "")).strip()
    purpose = str(payload.get("purpose", "")).strip()
    host_name = str(payload.get("host_name", "")).strip()
    department = str(payload.get("department", "")).strip()
    language = str(payload.get("language", "en")).strip().lower()
    id_proof_type = str(payload.get("id_proof_type", "Government ID")).strip() or "Government ID"

    if language not in LANGUAGE_LABELS:
        language = "en"

    if not full_name or not phone or not purpose or not department:
        return (
            jsonify(
                {
                    "ok": False,
                    "error": "Full name, phone number, purpose of visit, and department are required.",
                }
            ),
            400,
        )

    record = save_visitor_record(
        full_name=full_name,
        phone=phone,
        email=email,
        purpose=purpose,
        host_name=host_name,
        department=department,
        language=language,
        id_proof_type=id_proof_type,
    )
    return jsonify({"ok": True, "visitor": record}), 201


@app.route("/api/tts")
def tts_fallback():
    """Server-side gTTS fallback for Telugu, Hindi, and English speech output."""
    text = (request.args.get("text", "") or "").strip()
    lang = (request.args.get("lang", "en") or "en").strip().lower()
    if lang not in LANGUAGE_LABELS:
        lang = "en"
    if not text:
        return jsonify({"error": "Missing text parameter"}), 400
    text = text[:450]

    try:
        buffer = io.BytesIO()
        tts = gTTS(text=text, lang=lang, slow=False)
        tts.write_to_fp(buffer)
        buffer.seek(0)
        return Response(
            buffer.getvalue(),
            mimetype="audio/mpeg",
            headers={"Cache-Control": "no-store"},
        )
    except Exception as exc:
        return jsonify({"error": "TTS fallback unavailable", "detail": str(exc)}), 503


@app.route("/security")
@officer_required
def security_dashboard():
    active_filter = request.args.get("filter", "all").lower()
    stats = get_dashboard_stats()
    conn = get_db_connection()

    visitors = conn.execute(
        "SELECT * FROM visitors ORDER BY id DESC"
    ).fetchall()

    if active_filter == "student":
        logs = conn.execute(
            "SELECT * FROM access_logs WHERE person_type = 'Student' ORDER BY id DESC LIMIT 50"
        ).fetchall()
    elif active_filter == "faculty":
        logs = conn.execute(
            "SELECT * FROM access_logs WHERE person_type = 'Faculty' ORDER BY id DESC LIMIT 50"
        ).fetchall()
    elif active_filter == "visitor":
        logs = conn.execute(
            "SELECT * FROM access_logs WHERE person_type = 'Visitor' ORDER BY id DESC LIMIT 50"
        ).fetchall()
    elif active_filter == "pending":
        logs = conn.execute(
            "SELECT * FROM access_logs WHERE status = 'Pending' ORDER BY id DESC LIMIT 50"
        ).fetchall()
    else:
        active_filter = "all"
        logs = conn.execute(
            "SELECT * FROM access_logs ORDER BY id DESC LIMIT 50"
        ).fetchall()

    conn.close()
    return render_template(
        "security.html",
        stats=stats,
        visitors=visitors,
        logs=logs,
        active_filter=active_filter,
    )


@app.route("/security/visitor/<int:visitor_id>/<action>", methods=["POST"])
@officer_required
def update_visitor_status(visitor_id, action):
    status_map = {
        "approve": ("Pending", "Approved", "Approval", "Pass approved"),
        "reject": ("Pending", "Rejected", "Rejection", "Entry request declined"),
        "checkin": ("Approved", "Checked In", "Entry", "Visitor entered campus"),
        "checkout": ("Checked In", "Checked Out", "Exit", "Visitor exited campus"),
    }
    if action not in status_map:
        flash("Invalid security action requested.", "error")
        return redirect(url_for("security_dashboard"))

    old_status, new_status, log_action, note = status_map[action]
    officer = current_officer()
    if not officer:
        return "Security officer login required.", 403
    note += f" by security officer {officer['username']}"
    conn = get_db_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        visitor = conn.execute(
            "SELECT * FROM visitors WHERE id = ?", (visitor_id,)
        ).fetchone()
        if visitor is None or visitor["status"] != old_status:
            conn.rollback()
            flash("Action not allowed for this visitor's current status. Refresh the dashboard.", "error")
            return redirect(url_for("security_dashboard"), code=303)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "UPDATE visitors SET status = ? WHERE id = ? AND status = ?",
            (new_status, visitor_id, old_status),
        )
        conn.execute(
            """
            INSERT INTO access_logs (
                person_type, reference_id, full_name, department,
                purpose, action, status, timestamp, notes
            )
            VALUES ('Visitor', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                visitor["pass_code"], visitor["full_name"], visitor["department"],
                visitor["purpose"], log_action, new_status, timestamp, note,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    flash(f"Visitor {visitor['full_name']} ({visitor['pass_code']}) marked as {new_status}.", "success")
    return redirect(url_for("security_dashboard"), code=303)


@app.route("/navigation")
def campus_navigation():
    conn = get_db_connection()
    locations = conn.execute(
        "SELECT * FROM campus_locations ORDER BY category, name"
    ).fetchall()
    conn.close()
    return render_template("navigation.html", locations=locations)


@app.route("/qr")
def qr_access():
    target_path = request.args.get("target", "/")
    if not target_path.startswith("/"):
        target_path = "/"
    target_url = urljoin(request.host_url, target_path.lstrip("/"))
    return render_template("qr.html", target_url=target_url, target_path=target_path)


@app.route("/qr-code.svg")
def qr_code_svg():
    target_path = request.args.get("target", "/")
    if not target_path.startswith("/"):
        target_path = "/"
    target_url = urljoin(request.host_url, target_path.lstrip("/"))

    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(target_url, image_factory=factory, box_size=10, border=2)
    buffer = io.BytesIO()
    img.save(buffer)
    return Response(buffer.getvalue(), mimetype="image/svg+xml")


@app.route("/health")
def health_check():
    return jsonify(
        {
            "status": "ok",
            "app": "CampusConnect AI",
            "stage": 2,
            "voice_assistant": "multilingual-conversational",
            "languages": ["en", "te", "hi"],
            "database": "sqlite",
        }
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
