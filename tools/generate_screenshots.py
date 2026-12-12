#!/usr/bin/env python3
"""
Generate documentation screenshots of the School Maintenance Command Centre.

Runs the real application against an isolated, throwaway configuration with:
  * generic branding (placeholder logo, "SCHOOL" ticket prefix)
  * synthetic demo tickets
  * a local HTTP server serving a Google-Form-shaped CSV so the background
    daemon actually ingests rows and the Daemon Log shows genuine output

Nothing produced here contains client data.
"""

import csv
import json
import os
import pathlib
import random
import sqlite3
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer

REPO = pathlib.Path(__file__).resolve().parent.parent
OUT = REPO / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

# ── Isolated runtime environment ────────────────────────────────────────────
TMP = pathlib.Path(tempfile.mkdtemp(prefix="shotenv_"))
os.environ["HOME"] = str(TMP)
os.environ["QT_QPA_PLATFORM"] = "offscreen"
APPDATA = TMP / "Library" / "Application Support" / "SchoolMaintenance"
APPDATA.mkdir(parents=True, exist_ok=True)

random.seed(20260812)

CATEGORIES = [
    ("Electrical", "Lighting Failure", "Wall light flickering in the corridor"),
    ("Electrical", "Socket Not Working", "Power socket has no output"),
    ("Plumbing", "Tap Leak", "Tap dripping continuously near the washbasin"),
    ("Plumbing", "Blocked Drain", "Washroom drain backing up"),
    ("HVAC", "Air Conditioning", "AC unit not cooling the room"),
    ("HVAC", "Ventilation", "Exhaust fan stopped working"),
    ("IT & AV", "Projector", "Projector lamp flickering, no signal"),
    ("IT & AV", "Computer Lab", "Desktop not powering on"),
    ("Furniture", "Desk & Chair", "Student chair broken, wheel missing"),
    ("Furniture", "Cabinet", "Cabinet door hinge detached"),
    ("Sanitation", "Soap Dispenser", "Dispenser empty and leaking"),
    ("Grounds", "Outdoor Area", "Playground equipment loose and unsafe"),
    ("Structural", "Ceiling", "Water stain spreading on ceiling tile"),
    ("Safety Equipment", "Fire Extinguisher", "Extinguisher gauge past service date"),
    ("Glass & Windows", "Window Pane", "Cracked window pane in stairwell"),
]

NAMES = [
    ("Sample User 01", "Teacher", "Science"),
    ("Sample User 02", "Lab Technician", "Physics"),
    ("Sample User 03", "Admin Staff", "Administration"),
    ("Sample User 04", "Housekeeping", "Facilities"),
    ("Sample User 05", "Teacher", "Mathematics"),
    ("Sample User 06", "Coordinator", "Examinations"),
    ("Sample User 07", "Technician", "IT"),
    ("Sample User 08", "Teacher", "English"),
]

BLOCKS = ["Block A", "Block B", "Block C", "Block D", "Library", "Admin Block", "Sports Block"]
LOCATIONS = [
    "Room 101", "Room 204", "Corridor Level 2", "Science Lab 1", "Computer Lab 3",
    "Staff Room", "Library Reading Hall", "Main Lobby", "Washroom (Block C)",
    "Lecture Hall 2", "Server Room", "Cafeteria", "Exam Hall", "Store Room",
]
PRIORITIES = ["Urgent", "High", "Medium", "Low"]
STATUSES = ["Open", "In Progress", "Awaiting Response", "Resolved", "Closed"]
ASSIGNEES = ["Facility Team", "Electrician", "Plumber", "HVAC Technician", "IT Support", "Carpenter"]

CFG = {
    "sender_email": "YOUR_SENDER_EMAIL@example.com",
    "sender_password": "YOUR_APP_PASSWORD_HERE",
    "admin_email": "YOUR_ADMIN_EMAIL@example.com",
    "csv_url": "http://127.0.0.1:8765/responses.csv",
    "school_prefix": "SCHOOL",
    "poll_interval": 2,
    "logo_path": str(REPO / "logo_1024.png"),
    "sla": {"Urgent": 5, "High": 24, "Medium": 72, "Low": 168},
}


def seed_tickets():
    """Populate the local SQLite database with synthetic tickets."""
    db = APPDATA / "maintenance.db"
    conn = sqlite3.connect(db)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS tickets (
        ticket_id TEXT PRIMARY KEY, timestamp TEXT, verified_email TEXT,
        full_name TEXT, designation TEXT, emp_code TEXT, department TEXT,
        subject TEXT, block TEXT, room_type TEXT, specific_location TEXT,
        priority TEXT, category TEXT, sub_category TEXT, description TEXT,
        attachments TEXT, submitter_email TEXT, status TEXT, assigned_to TEXT,
        last_updated TEXT, resolution_notes TEXT, resolution_date TEXT,
        sla_breach INTEGER DEFAULT 0, reply_count INTEGER DEFAULT 0,
        mail_respondent_registered_sent INTEGER DEFAULT 0,
        mail_admin_registered_sent INTEGER DEFAULT 0, mail_initiated_sent INTEGER DEFAULT 0,
        mail_resolved_sent INTEGER DEFAULT 0, mail_closed_sent INTEGER DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT, timestamp TEXT,
        direction TEXT, sender_name TEXT, email_body TEXT, attachments TEXT,
        reply_count INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT, ticket_id TEXT,
        old_status TEXT, new_status TEXT, admin_note TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS analytics_cache (
        metric TEXT PRIMARY KEY, value TEXT, timestamp TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS config (key TEXT PRIMARY KEY, value TEXT)""")

    now = datetime.now()
    rows, audits = [], []
    for i in range(1, 47):
        name, desig, dept = random.choice(NAMES)
        cat, sub, desc = random.choice(CATEGORIES)
        priority = random.choices(PRIORITIES, weights=[12, 26, 42, 20])[0]
        status = random.choices(STATUSES, weights=[30, 22, 12, 26, 10])[0]
        offset = random.randint(0, 88)
        ts = now - timedelta(days=offset, hours=random.randint(0, 23),
                             minutes=random.randint(0, 59))
        tid = f"SCHOOL-{ts.year}-{i:04d}"
        breach = 1 if (status in ("Open", "In Progress") and offset > 10
                       and random.random() < 0.22) else 0
        resolved = ts + timedelta(hours=random.randint(4, 60)) if status in ("Resolved", "Closed") else ""
        notes = ("Replaced faulty component and verified operation."
                 if status in ("Resolved", "Closed") else "")
        rows.append((
            tid, ts.strftime("%d/%m/%Y %H:%M:%S"), f"sample.user{i:02d}@example.com", name, desig,
            f"EMP{1000+i}", dept, f"{sub} — {cat}", random.choice(BLOCKS),
            random.choice(["Classroom", "Laboratory", "Corridor", "Office", "Washroom"]),
            random.choice(LOCATIONS), priority, cat, sub, desc, "",
            f"sample.user{i:02d}@example.com", status,
            random.choice(ASSIGNEES) if status != "Open" else "",
            (ts + timedelta(hours=6)).isoformat(), notes, resolved, breach,
            random.randint(0, 4), 1, 1, 1 if status != "Open" else 0,
            1 if status in ("Resolved", "Closed") else 0, 1 if status == "Closed" else 0,
        ))
        audits.append(((ts + timedelta(hours=1)).isoformat(), tid, "Open", status,
                       f"Status updated to {status}"))
    cols = ["ticket_id", "timestamp", "verified_email", "full_name", "designation",
            "emp_code", "department", "subject", "block", "room_type",
            "specific_location", "priority", "category", "sub_category", "description",
            "attachments", "submitter_email", "status", "assigned_to", "last_updated",
            "resolution_notes", "resolution_date", "sla_breach", "reply_count",
            "mail_respondent_registered_sent", "mail_admin_registered_sent",
            "mail_initiated_sent", "mail_resolved_sent", "mail_closed_sent"]
    placeholders = ",".join(["?"] * len(cols))
    c.executemany(
        f"INSERT OR REPLACE INTO tickets ({','.join(cols)}) VALUES ({placeholders})",
        rows,
    )
    c.executemany("INSERT INTO audit_log (timestamp,ticket_id,old_status,new_status,admin_note)"
                  " VALUES (?,?,?,?,?)", audits)
    c.execute("INSERT OR REPLACE INTO config (key,value) VALUES ('last_form_index','0')")
    conn.commit()
    conn.close()
    print(f"[seed] {len(rows)} demo tickets written")


# ── Local Google-Form-shaped CSV feed for the daemon ────────────────────────
CSV_HEADER = [
    "Timestamp", "Verified Email", "Full Name", "Designation", "Emp Code", "Department",
    "Subject", "Block", "Room Type", "Specific Location", "Priority", "Category",
    "Sub-Category 1", "Sub-Category 2", "Sub-Category 3", "Sub-Category 4", "Sub-Category 5",
    "Description", "Attachments", "Submitter Email",
]

PENDING = [
    ["11/08/2026 09:14:22", "sample.user91@example.com", "Sample User 91", "Teacher",
     "EMP1091", "Physics", "Ceiling water stain spreading", "Block C", "Classroom",
     "Room 305", "High", "Structural", "Ceiling", "", "", "", "",
     "Water stain spreading across two ceiling tiles near the air vent.", "",
     "sample.user91@example.com"],
    ["11/08/2026 10:02:47", "sample.user92@example.com", "Sample User 92", "Technician",
     "EMP1092", "Facilities", "Exhaust fan stopped", "Block A", "Washroom",
     "Washroom (Block A)", "Medium", "HVAC", "Ventilation", "", "", "", "",
     "Exhaust fan in the washroom has stopped working completely.", "",
     "sample.user92@example.com"],
]


class CSVHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = "\n".join(
            [",".join(CSV_HEADER)] +
            [",".join(f'"{c}"' for c in row) for row in PENDING]
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/csv")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    seed_tickets()
    (APPDATA / "school_settings.json").write_text(json.dumps(CFG, indent=2))

    server = HTTPServer(("127.0.0.1", 8765), CSVHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print("[server] local CSV feed on http://127.0.0.1:8765/responses.csv")

    sys.path.insert(0, str(REPO))
    import importlib.util
    spec = importlib.util.spec_from_file_location("app", str(REPO / "School_Maintenance_App.py"))
    app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(app)

    from PyQt5.QtWidgets import QApplication, QTabWidget
    from PyQt5.QtCore import QDate

    qapp = QApplication(sys.argv)
    app._apply_light_palette(qapp)
    qapp.setStyleSheet(app.APP_STYLESHEET)

    win = app.MainWindow()
    win.resize(1440, 880)
    win.show()
    for _ in range(40):
        qapp.processEvents()
        time.sleep(0.05)

    def settle(rounds=30):
        for _ in range(rounds):
            qapp.processEvents()
            time.sleep(0.03)

    def shot(name, widget=None):
        settle()
        target = widget if widget is not None else win
        path = OUT / name
        target.grab().save(str(path))
        print(f"[shot] {name}  ({path.stat().st_size} bytes)")

    # 1. Ticket Operations
    win.tabs.setCurrentIndex(0)
    shot("01-ticket-operations.png")

    # 2-5. Analytics
    win.tabs.setCurrentIndex(1)
    win.an_tabs.setCurrentIndex(0)
    shot("02-analytics-overview.png")
    win.an_tabs.setCurrentIndex(2)
    shot("03-analytics-timeline.png")
    win.an_tabs.setCurrentIndex(3)
    shot("04-analytics-sla-resolution.png")

    # 6. Email Dispatcher
    win.tabs.setCurrentIndex(2)
    if win.em_ticket_combo.count():
        win.em_ticket_combo.setCurrentIndex(0)
    shot("05-email-dispatcher.png")

    # 7-8. Settings
    win.tabs.setCurrentIndex(3)
    settings_widget = win.tabs.widget(3)
    inner = settings_widget.findChildren(QTabWidget)
    inner = inner[0] if inner else None
    if inner is not None:
        inner.setCurrentIndex(1)
        shot("06-settings-email-config.png")
        inner.setCurrentIndex(2)
        shot("07-settings-email-templates.png")

    # 9. Daemon Log — let the daemon ingest the pending rows for real
    win.tabs.setCurrentIndex(4)
    deadline = time.time() + 20
    while time.time() < deadline:
        settle(20)
        if "ingested" in win.daemon_log.toPlainText():
            break
        time.sleep(0.5)
    shot("08-daemon-log.png")

    win.close()
    server.shutdown()
    print(f"\nScreenshots written to {OUT}")


if __name__ == "__main__":
    main()
