# CampusConnect AI – Intelligent Campus Visitor and Guest Management System

A responsive Stage 1 web application built with **HTML, CSS, JavaScript, Python Flask, and SQLite**.

## Features Included in Stage 1
- **Homepage (`/`)**: Clean responsive landing page with three main check-in categories (**Student**, **Faculty**, **Others**), live stats, multilingual UI switcher (`EN`, `తెలుగు`, `हिन्दी`), and a dedicated **Security Dashboard** option.
- **Student Check-In (`/student`)**: Verifies registered student name and ID against SQLite, logs Entry/Exit timestamps, and includes one-click sample records for quick testing.
- **Faculty Check-In (`/faculty`)**: Verifies registered faculty name, ID, and department against SQLite and logs Entry/Exit activity.
- **Others / Visitor Registration (`/visitor`)**: Visitor registration form paired with a Stage 1 AI-powered assistant preview (English, Telugu, Hindi) with quick prompts and browser Web Speech API voice input support.
- **Security Dashboard (`/security`)**: Separate console displaying KPI stats, pending visitor approvals (Approve / Reject / Check Out actions), and filterable access logs.
- **Campus Navigation (`/navigation`)**: Searchable directory of campus buildings, floors, and directions.
- **QR-Based Website Access (`/qr`)**: Generates scannable SVG QR codes pointing to the homepage or visitor registration page.

## Project Structure
```text
CampusConnect-Google/
├── app.py
├── database.py
├── requirements.txt
├── campusconnect.db       # Auto-created on first run
├── static/
│   ├── css/style.css
│   └── js/main.js
└── templates/
    ├── base.html
    ├── index.html
    ├── student.html
    ├── faculty.html
    ├── visitor.html
    ├── security.html
    ├── navigation.html
    └── qr.html
```

## Setup & Run (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```
Then open **http://127.0.0.1:5000** in your browser.

## Sample Test Records
- **Student**: `Aarav Sharma` / `STU2026001` (also `STU2026002`–`STU2026005`)
- **Faculty**: `Dr. Priya Menon` / `FAC1001` / `Computer Science` (also `FAC1002`–`FAC1005`)
