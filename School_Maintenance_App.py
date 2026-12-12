#!/usr/bin/env python3
"""
School_Maintenance_App.py  v1.2  (merged & corrected)
Generic School — Facility Command Centre

This build reconciles the two prior branches:
  • v1.0 contributed the full feature set: Ticket Ops (KPIs, filters, bulk
    update, manual entry, detail viewer), 5-chart Analytics Hub with date/
    granularity controls, Email Dispatcher, editable notification templates,
    background Google-Form polling + hourly SLA sweep, Settings sub-tabs
    (Email Config, Templates, Data Source, SLA, Danger Zone), and the Daemon
    Log — all of which v2.0 had accidentally dropped.
  • v1.1 contributed the branding layer: a forced-light palette (so nothing
    is invisible under a dark OS theme), a branded header bar with a
    dynamically configurable school logo, and a styled main/analytics tab
    bar — all of which are restored here on top of the full v1.0 feature set.

Combined feature list:
  ✦ Branded header bar + dynamic window/taskbar icon, logo set from Settings
  ✦ Forced light palette — nothing invisible in dark-OS environments
  ✦ Smooth, properly-ordered tab bar with consistent selection highlight
  ✦ Editable email templates for all 6 notification lifecycle events
  ✦ Analytics Hub: Overview / Category / Timeline / SLA / Heatmap sub-tabs
    with date-range + granularity filters
  ✦ Export dialog (Excel / CSV / HTML) with proper CheckableList tick-marks
  ✦ Manual ticket entry, bulk status update, full-detail ticket viewer
  ✦ Background Google-Form polling thread + hourly SLA breach sweep
  ✦ Settings → Danger Zone: truncate all DB records (kill switch)
  ✦ Fixed: FigureBase.subplots() figsize bug; SLA breach series calculation
"""

import sys, os, json, sqlite3, io, time, smtplib, webbrowser, subprocess
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import requests
import pandas as pd
import numpy as np

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QTableWidget, QTableWidgetItem, QPushButton, QLineEdit,
    QComboBox, QLabel, QTextEdit, QDialog, QMessageBox, QFileDialog,
    QGroupBox, QGridLayout, QFrame, QCheckBox, QScrollArea, QSpinBox,
    QDateEdit, QListWidget, QListWidgetItem, QAbstractItemView,
    QSizePolicy, QPlainTextEdit, QFormLayout, QSplitter, QHeaderView,
    QDialogButtonBox, QInputDialog, QSplashScreen
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QDate, QTimer
from PyQt5.QtGui import QColor, QFont, QPixmap, QPalette, QIcon

import matplotlib
matplotlib.use("Qt5Agg")
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# ─────────────────────────────────────────────────────────────────────────────
# LIGHT PALETTE — override OS dark mode so every widget is legible
# ─────────────────────────────────────────────────────────────────────────────
def _apply_light_palette(app: QApplication):
    p = QPalette()
    W   = QColor("#FFFFFF")
    BG  = QColor("#F8FAFC")
    TXT = QColor("#0F172A")
    MID = QColor("#E2E8F0")
    DIS = QColor("#94A3B8")
    BTN = QColor("#F1F5F9")

    p.setColor(QPalette.Window,          BG)
    p.setColor(QPalette.WindowText,      TXT)
    p.setColor(QPalette.Base,            W)
    p.setColor(QPalette.AlternateBase,   BG)
    p.setColor(QPalette.ToolTipBase,     W)
    p.setColor(QPalette.ToolTipText,     TXT)
    p.setColor(QPalette.Text,            TXT)
    p.setColor(QPalette.Button,          BTN)
    p.setColor(QPalette.ButtonText,      TXT)
    p.setColor(QPalette.BrightText,      QColor("#EF4444"))
    p.setColor(QPalette.Link,            QColor("#2563EB"))
    p.setColor(QPalette.Highlight,       QColor("#3B82F6"))
    p.setColor(QPalette.HighlightedText, W)
    p.setColor(QPalette.Mid,             MID)
    p.setColor(QPalette.Midlight,        QColor("#F1F5F9"))
    p.setColor(QPalette.Dark,            QColor("#CBD5E1"))
    p.setColor(QPalette.Shadow,          QColor("#94A3B8"))
    p.setColor(QPalette.Disabled, QPalette.Text,       DIS)
    p.setColor(QPalette.Disabled, QPalette.ButtonText, DIS)
    p.setColor(QPalette.Disabled, QPalette.WindowText, DIS)
    app.setPalette(p)

APP_STYLESHEET = """
/* ── Global resets ─────────────────────────────── */
QWidget {
    background: #F8FAFC;
    color: #0F172A;
    font-family: "Segoe UI", "SF Pro Text", Arial, sans-serif;
}
/* ── Outer tab bar (main navigation) ───────────── */
QTabWidget#mainTabs > QTabBar::tab {
    background: #E2E8F0;
    color: #475569;
    padding: 9px 20px;
    font-size: 12px;
    font-weight: 500;
    border: 1px solid #CBD5E1;
    border-bottom: none;
    border-radius: 6px 6px 0 0;
    margin-right: 2px;
    min-width: 110px;
}
QTabWidget#mainTabs > QTabBar::tab:selected {
    background: #FFFFFF;
    color: #1E3A8A;
    font-weight: 700;
    border-top: 3px solid #3B82F6;
    border-left: 1px solid #CBD5E1;
    border-right: 1px solid #CBD5E1;
}
QTabWidget#mainTabs > QTabBar::tab:hover:!selected {
    background: #DBEAFE;
    color: #1D4ED8;
}
QTabWidget#mainTabs::pane {
    border: 1px solid #CBD5E1;
    border-top: none;
    background: #FFFFFF;
    border-radius: 0 6px 6px 6px;
}
/* ── Inner (analytics) tab bar ─────────────────── */
QTabWidget#analyticsTabs > QTabBar::tab {
    background: #F1F5F9;
    color: #64748B;
    padding: 6px 14px;
    font-size: 11px;
    border: 1px solid #E2E8F0;
    border-bottom: none;
    border-radius: 4px 4px 0 0;
    margin-right: 2px;
}
QTabWidget#analyticsTabs > QTabBar::tab:selected {
    background: #FFFFFF;
    color: #1E3A8A;
    font-weight: 600;
    border-top: 2px solid #6366F1;
}
QTabWidget#analyticsTabs > QTabBar::tab:hover:!selected {
    background: #E0E7FF;
}
QTabWidget#analyticsTabs::pane {
    border: 1px solid #E2E8F0;
    border-top: none;
    background: #FFFFFF;
}
/* ── Line edits, combos ─────────────────────────── */
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus,
QSpinBox:focus, QDateEdit:focus {
    border: 2px solid #3B82F6;
}
QComboBox QAbstractItemView {
    background: #FFFFFF;
    color: #0F172A;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}
"""

# ─────────────────────────────────────────────────────────────────────────────
# SETTINGS  &  DATA STORAGE LOCATION
# ─────────────────────────────────────────────────────────────────────────────
def _app_data_dir() -> str:
    """
    Returns a per-user, always-writable folder to store the database and
    settings file, following each OS's own convention:
      macOS   -> ~/Library/Application Support/SchoolMaintenance/
      Windows -> %APPDATA%\\SchoolMaintenance\\
      Linux   -> ~/.local/share/SchoolMaintenance/

    This matters specifically for the PACKAGED app: a bare relative filename
    like "maintenance.db" resolves against the process's current working
    directory, which for a double-clicked .app/.exe is NOT the folder the
    app lives in — on macOS it's typically your home folder, on Windows it's
    usually (but not always) the .exe's folder. That makes data land in an
    inconsistent, sometimes-unwritable place. Using the OS's real app-data
    directory instead guarantees a stable, writable, predictable location
    every time, regardless of where the app itself is installed or how it's
    launched.
    """
    app_folder_name = "SchoolMaintenance"
    if sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~"), "Library", "Application Support")
    elif sys.platform == "win32":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")

    path = os.path.join(base, app_folder_name)
    os.makedirs(path, exist_ok=True)
    return path


SETTINGS_FILE = os.path.join(_app_data_dir(), "school_settings.json")
DB_NAME       = os.path.join(_app_data_dir(), "maintenance.db")

TEMPLATE_VARS_HELP = (
    "{ticket_id}  {full_name}  {subject}  {block}  {specific_location}  "
    "{priority}  {priority_upper}  {department}  {designation}  {emp_code}  "
    "{category}  {sub_category}  {description}  {verified_email}  "
    "{assigned_to}  {resolution_notes}  {school_prefix}"
)

DEFAULT_TEMPLATES = {
    "respondent_registered_subject": "[{ticket_id}] Maintenance Request Registered — {school_prefix}",
    "respondent_registered_body": (
        "Hello {full_name},\n\n"
        "Your maintenance request has been successfully logged:\n\n"
        "  Ticket ID   : {ticket_id}\n"
        "  Subject     : {subject}\n"
        "  Location    : {block} – {specific_location}\n"
        "  Priority    : {priority}\n\n"
        "Our facility team will address this within SLA parameters.\n\n"
        "Regards,\nFacility Management Team\n{school_prefix} International School"
    ),
    "admin_alert_subject": "[{priority_upper}] New Ticket {ticket_id} — {category}",
    "admin_alert_body": (
        "A new {priority_upper} priority maintenance request has been submitted:\n\n"
        "  Ticket ID   : {ticket_id}\n"
        "  Submitted by: {full_name} ({designation}, {department})\n"
        "  Emp Code    : {emp_code}\n"
        "  Email       : {verified_email}\n"
        "  Location    : {block} – {specific_location}\n"
        "  Category    : {category} › {sub_category}\n"
        "  Description : {description}"
    ),
    "initiated_subject": "[{ticket_id}] Work Initiated on Your Request",
    "initiated_body": (
        "Hello {full_name},\n\n"
        "Work has been initiated on your maintenance request ({ticket_id}).\n\n"
        "  Subject     : {subject}\n"
        "  Location    : {block} – {specific_location}\n"
        "  Technician  : {assigned_to}\n\n"
        "We will notify you once the issue is resolved.\n\n"
        "Regards,\nFacility Management Team\n{school_prefix} International School"
    ),
    "resolved_subject": "[{ticket_id}] Maintenance Request Resolved",
    "resolved_body": (
        "Hello {full_name},\n\n"
        "Your maintenance request ({ticket_id}) has been marked as RESOLVED.\n\n"
        "  Location    : {block} – {specific_location}\n"
        "  Issue       : {sub_category}\n"
        "  Resolution  : {resolution_notes}\n\n"
        "Please raise a new request if the issue recurs.\n\n"
        "Regards,\nFacility Management Team\n{school_prefix} International School"
    ),
    "closed_subject": "[{ticket_id}] Ticket Closed — {school_prefix} Facility",
    "closed_body": (
        "Hello {full_name},\n\n"
        "Ticket {ticket_id} has been formally closed.\n\n"
        "Thank you for using the {school_prefix} Facility Management System.\n\n"
        "Regards,\nFacility Management Team\n{school_prefix} International School"
    ),
    "info_needed_subject": "[{ticket_id}] Additional Information Required",
    "info_needed_body": (
        "Hello {full_name},\n\n"
        "Our facility team requires additional information to proceed with "
        "your request ({ticket_id}).\n\n"
        "  Subject     : {subject}\n\n"
        "Please reply to this email at your earliest convenience.\n\n"
        "Regards,\nFacility Management Team\n{school_prefix} International School"
    ),
}

DEFAULT_SETTINGS = {
    # PLACEHOLDER VALUES — replace these with your own credentials before use.
    "sender_email":    "YOUR_SENDER_EMAIL@example.com",
    "sender_password": "YOUR_APP_PASSWORD_HERE",
    "admin_email":     "YOUR_ADMIN_EMAIL@example.com",
    "csv_url":         "https://docs.google.com/spreadsheets/d/e/YOUR_SHEET_ID/pub?output=csv",
    "school_prefix":   "SCHOOL",
    "poll_interval":   10,
    "logo_path":       "logo_1024.png",
    "sla":             {"Urgent": 5, "High": 24, "Medium": 72, "Low": 168},
    "templates":       dict(DEFAULT_TEMPLATES),
}


_SCHOOL_PREFIX_CACHE = "SCHOOL"


def load_settings() -> dict:
    global _SCHOOL_PREFIX_CACHE
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                s = json.load(f)
            for k, v in DEFAULT_SETTINGS.items():
                if k not in s:
                    s[k] = v
            tmpl = s.setdefault("templates", {})
            for k, v in DEFAULT_TEMPLATES.items():
                tmpl.setdefault(k, v)
            _SCHOOL_PREFIX_CACHE = s.get("school_prefix", "SCHOOL") or "SCHOOL"
            return s
        except Exception:
            pass
    _SCHOOL_PREFIX_CACHE = DEFAULT_SETTINGS.get("school_prefix", "SCHOOL")
    return {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULT_SETTINGS.items()}


def save_settings(s: dict):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(s, f, indent=2)


# ─────────────────────────────────────────────────────────────────────────────
# DATABASE
# ─────────────────────────────────────────────────────────────────────────────
def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id   TEXT PRIMARY KEY,
            timestamp   TEXT, verified_email TEXT,
            full_name   TEXT, designation TEXT, emp_code TEXT, department TEXT,
            subject     TEXT, block TEXT, room_type TEXT, specific_location TEXT,
            priority    TEXT, category TEXT, sub_category TEXT,
            description TEXT, attachments TEXT, submitter_email TEXT,
            status      TEXT, assigned_to TEXT, last_updated TEXT,
            resolution_notes TEXT, resolution_date TEXT,
            sla_breach  INTEGER DEFAULT 0, reply_count INTEGER DEFAULT 0,
            mail_respondent_registered_sent INTEGER DEFAULT 0,
            mail_admin_registered_sent      INTEGER DEFAULT 0,
            mail_initiated_sent             INTEGER DEFAULT 0,
            mail_resolved_sent              INTEGER DEFAULT 0,
            mail_closed_sent                INTEGER DEFAULT 0
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT, timestamp TEXT, direction TEXT,
            sender_name TEXT, email_body TEXT, attachments TEXT, reply_count INTEGER
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT, ticket_id TEXT,
            old_status TEXT, new_status TEXT, admin_note TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS analytics_cache (
            metric TEXT PRIMARY KEY, value TEXT, timestamp TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY, value TEXT
        )
    """)
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────────────────────────────────────
class _SafeDict(dict):
    def __missing__(self, key):
        return f"{{{key}}}"


def render_template(template: str, td: dict) -> str:
    """Fill {variable} placeholders in a template from a ticket dict."""
    ctx = _SafeDict({k: (str(v) if v is not None else "") for k, v in td.items()})
    ctx.setdefault("school_prefix", _SCHOOL_PREFIX_CACHE)
    ctx["priority_upper"]   = (td.get("priority") or "MEDIUM").upper()
    ctx["assigned_to"]      = td.get("assigned_to") or "Facility Team"
    ctx["resolution_notes"] = td.get("resolution_notes") or "Issue resolved."
    try:
        return template.format_map(ctx)
    except Exception:
        return template


def get_db():
    return sqlite3.connect(DB_NAME)


def send_smtp_email(to_email: str, subject: str, body: str, cfg: dict = None):
    if cfg is None:
        cfg = load_settings()
    sender = cfg.get("sender_email", "")
    pwd    = cfg.get("sender_password", "")
    if not sender or not pwd or not to_email:
        return False, "SMTP not configured or recipient missing."
    try:
        msg = MIMEMultipart()
        msg["From"], msg["To"], msg["Subject"] = sender, to_email, subject
        msg.attach(MIMEText(body, "plain"))
        srv = smtplib.SMTP("smtp.gmail.com", 587)
        srv.starttls()
        srv.login(sender, pwd)
        srv.send_message(msg)
        srv.quit()
        return True, "Sent"
    except Exception as e:
        return False, str(e)


def safe_get(row, idx: int, default: str = "") -> str:
    try:
        val = row.iloc[idx] if hasattr(row, "iloc") else row[idx]
        return default if pd.isna(val) else str(val).strip()
    except (IndexError, KeyError):
        return default


def parse_datetime(series):
    """
    Parse a timestamp column that may hold either format:
      * DD/MM/YYYY HH:MM:SS  — as exported by a Google Form CSV
      * ISO-8601             — as written by the app itself (last_updated,
                               resolution_date)
    ISO is tried first because parsing an ISO string with dayfirst=True
    silently yields the wrong date or NaT.
    """
    out = pd.to_datetime(series, errors="coerce", format="ISO8601")
    missing = out.isna()
    if missing.any():
        out.loc[missing] = pd.to_datetime(
            series[missing], errors="coerce", dayfirst=True
        )
    return out


def generate_ticket_id(conn, prefix: str) -> str:
    c = conn.cursor()
    year = datetime.now().year
    c.execute("SELECT ticket_id FROM tickets WHERE ticket_id LIKE ?", (f"{prefix}-{year}-%",))
    existing = c.fetchall()
    max_num  = max(
        (int(t[0].split("-")[2]) for t in existing if len(t[0].split("-")) == 3),
        default=0,
    )
    return f"{prefix}-{year}-{str(max_num + 1).zfill(4)}"


def get_last_processed() -> int:
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT value FROM config WHERE key='last_form_index'")
    row = c.fetchone()
    conn.close()
    return int(row[0]) if row else -1


def set_last_processed(index: int):
    conn = get_db()
    c = conn.cursor()
    c.execute("REPLACE INTO config (key,value) VALUES ('last_form_index',?)", (str(index),))
    conn.commit()
    conn.close()


def fetch_tickets_dataframe() -> pd.DataFrame:
    conn = get_db()
    df = pd.read_sql_query("SELECT * FROM tickets ORDER BY timestamp DESC", conn)
    conn.close()
    return df


def update_ticket_in_db(ticket_id, new_status, notes, assigned_to, flag=None):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT status FROM tickets WHERE ticket_id=?", (ticket_id,))
    res = c.fetchone()
    old_status = res[0] if res else "Unknown"
    now_str  = datetime.now().isoformat()
    res_date = now_str if new_status in ("Resolved", "Closed") else ""
    c.execute(
        "UPDATE tickets SET status=?,resolution_notes=?,assigned_to=?,last_updated=?,resolution_date=? "
        "WHERE ticket_id=?",
        (new_status, notes, assigned_to, now_str, res_date, ticket_id),
    )
    if flag:
        c.execute(f"UPDATE tickets SET {flag}=1 WHERE ticket_id=?", (ticket_id,))
    c.execute(
        "INSERT INTO audit_log (timestamp,ticket_id,old_status,new_status,admin_note) VALUES (?,?,?,?,?)",
        (now_str, ticket_id, old_status, new_status, notes),
    )
    conn.commit()
    conn.close()


def truncate_all_records():
    """Kill switch: wipe all operational data from the database."""
    conn = get_db()
    c = conn.cursor()
    for tbl in ("tickets", "conversations", "audit_log", "analytics_cache"):
        c.execute(f"DELETE FROM {tbl}")
    c.execute("DELETE FROM config WHERE key='last_form_index'")
    conn.commit()
    conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# CHECKABLE LIST WIDGET  — proper tick-mark checkbox items
# ─────────────────────────────────────────────────────────────────────────────
class CheckableList(QListWidget):
    """A QListWidget where every item carries an independent Qt.Checked tick-mark."""

    def __init__(self, items=None, parent=None):
        super().__init__(parent)
        self.setMaximumHeight(150)
        self.setSpacing(1)
        self.setStyleSheet(
            "QListWidget { border:1px solid #cbd5e1; border-radius:4px; }"
            "QListWidget::item { padding:3px 6px; }"
            "QListWidget::item:selected { background:#e0f2fe; color:#0c4a6e; }"
        )
        if items:
            for it in items:
                self.add_item(str(it))

    def add_item(self, text: str, checked: bool = True):
        item = QListWidgetItem(text)
        item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
        self.addItem(item)

    def checked_texts(self) -> list:
        return [
            self.item(i).text()
            for i in range(self.count())
            if self.item(i).checkState() == Qt.Checked
        ]

    def set_all(self, state: bool):
        for i in range(self.count()):
            self.item(i).setCheckState(Qt.Checked if state else Qt.Unchecked)


# ─────────────────────────────────────────────────────────────────────────────
# EXPORT DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class ExportDialog(QDialog):
    def __init__(self, df: pd.DataFrame, parent=None):
        super().__init__(parent)
        self.df = df
        self.cfg = load_settings()
        self.prefix = self.cfg.get("school_prefix", "SCHOOL") or "SCHOOL"
        self.setWindowTitle("Export Ticket Records")
        self.setMinimumSize(800, 660)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # ── Date Range ────────────────────────────────────────────────────────
        dg = QGroupBox("📅  Date Range  (based on submission timestamp)")
        dl = QHBoxLayout(dg)
        self.all_dates_chk = QCheckBox("All dates")
        self.all_dates_chk.stateChanged.connect(self._toggle_dates)
        dl.addWidget(self.all_dates_chk)
        dl.addSpacing(12)
        dl.addWidget(QLabel("From:"))
        self.from_date = QDateEdit(QDate.currentDate().addDays(-30))
        self.from_date.setCalendarPopup(True)
        dl.addWidget(self.from_date)
        dl.addWidget(QLabel("  To:"))
        self.to_date = QDateEdit(QDate.currentDate())
        self.to_date.setCalendarPopup(True)
        dl.addWidget(self.to_date)
        dl.addStretch()
        layout.addWidget(dg)

        # ── Filters ───────────────────────────────────────────────────────────
        filter_grp = QGroupBox("🔘  Record Filters  (tick items to include)")
        fl = QHBoxLayout(filter_grp)
        fl.setSpacing(12)

        def make_cl_section(title, items):
            box = QGroupBox(title)
            box.setMinimumWidth(170)
            vb  = QVBoxLayout(box)
            vb.setSpacing(4)

            btn_row = QHBoxLayout()
            all_btn  = QPushButton("✔ All")
            none_btn = QPushButton("✘ None")
            for b in (all_btn, none_btn):
                b.setMaximumWidth(58)
                b.setStyleSheet(
                    "QPushButton{font-size:10px;padding:2px 4px;"
                    "border:1px solid #94a3b8;border-radius:3px;}"
                    "QPushButton:hover{background:#e0f2fe;}"
                )
            btn_row.addWidget(all_btn)
            btn_row.addWidget(none_btn)
            btn_row.addStretch()
            vb.addLayout(btn_row)

            cl = CheckableList(items)
            vb.addWidget(cl)
            all_btn.clicked.connect(lambda: (cl.set_all(True),  self._update_preview()))
            none_btn.clicked.connect(lambda: (cl.set_all(False), self._update_preview()))
            cl.itemChanged.connect(self._update_preview)
            fl.addWidget(box)
            return cl

        self.status_cl = make_cl_section(
            "Status",
            ["Open", "In Progress", "Awaiting Response", "Resolved", "Closed"],
        )
        cats = sorted(self.df["category"].dropna().unique()) if "category" in self.df.columns else []
        self.cat_cl   = make_cl_section("Category", cats)
        self.prio_cl  = make_cl_section("Priority", ["Urgent", "High", "Medium", "Low"])
        layout.addWidget(filter_grp)

        # ── Column Selector ───────────────────────────────────────────────────
        col_grp = QGroupBox("📋  Columns to Export  (tick to include)")
        col_hl  = QHBoxLayout(col_grp)

        self.col_cl = CheckableList(parent=self)
        self.col_cl.setMaximumHeight(100)
        self.col_cl.itemChanged.connect(self._update_preview)

        EXPORT_COLS = [
            "ticket_id", "timestamp", "full_name", "designation", "emp_code",
            "department", "verified_email", "submitter_email", "block",
            "room_type", "specific_location", "priority", "category",
            "sub_category", "description", "status", "assigned_to",
            "last_updated", "resolution_notes", "resolution_date", "sla_breach",
        ]
        for col in EXPORT_COLS:
            if col in self.df.columns:
                self.col_cl.add_item(col, checked=True)
        col_hl.addWidget(self.col_cl)

        btn_cv = QVBoxLayout()
        all_c  = QPushButton("✔ All")
        none_c = QPushButton("✘ None")
        for b in (all_c, none_c):
            b.setMaximumWidth(62)
            b.setStyleSheet(
                "QPushButton{font-size:10px;padding:3px;border:1px solid #94a3b8;border-radius:3px;}"
                "QPushButton:hover{background:#e0f2fe;}"
            )
        all_c.clicked.connect(lambda: (self.col_cl.set_all(True),  self._update_preview()))
        none_c.clicked.connect(lambda: (self.col_cl.set_all(False), self._update_preview()))
        btn_cv.addWidget(all_c)
        btn_cv.addWidget(none_c)
        btn_cv.addStretch()
        col_hl.addLayout(btn_cv)
        layout.addWidget(col_grp)

        # ── Format ────────────────────────────────────────────────────────────
        fg = QGroupBox("💾  Export Format")
        fl2 = QHBoxLayout(fg)
        self.fmt_combo = QComboBox()
        self.fmt_combo.addItems([
            "Excel (.xlsx) — Summary + Per-Status + Category + Weekly Trend + Audit sheets",
            "CSV (.csv)  — flat export",
            "HTML Report  — opens in browser",
        ])
        self.fmt_combo.setMinimumWidth(500)
        fl2.addWidget(self.fmt_combo)
        fl2.addStretch()
        layout.addWidget(fg)

        # ── Preview ───────────────────────────────────────────────────────────
        self.preview_lbl = QLabel()
        self.preview_lbl.setStyleSheet(
            "font-weight:bold; padding:6px 10px; color:#1e3a8a;"
            "background:#eff6ff; border-radius:4px; border:1px solid #bfdbfe;"
        )
        layout.addWidget(self.preview_lbl)

        for w in (self.from_date, self.to_date):
            w.dateChanged.connect(self._update_preview)
        self.all_dates_chk.stateChanged.connect(self._update_preview)
        self._update_preview()

        # ── Buttons ───────────────────────────────────────────────────────────
        bl = QHBoxLayout()
        exp_btn = QPushButton("📥  Export Now")
        exp_btn.setStyleSheet(
            "QPushButton{background:#4f46e5;color:white;font-weight:bold;"
            "padding:10px 24px;font-size:13px;border-radius:5px;}"
            "QPushButton:hover{background:#4338ca;}"
        )
        exp_btn.clicked.connect(self._do_export)
        bl.addWidget(exp_btn)
        cancel = QPushButton("Cancel")
        cancel.setStyleSheet("padding:10px 16px; border-radius:5px;")
        cancel.clicked.connect(self.reject)
        bl.addWidget(cancel)
        bl.addStretch()
        layout.addLayout(bl)

    def _toggle_dates(self):
        locked = self.all_dates_chk.isChecked()
        self.from_date.setEnabled(not locked)
        self.to_date.setEnabled(not locked)

    def _filtered(self) -> pd.DataFrame:
        df = self.df.copy()
        if not self.all_dates_chk.isChecked() and "timestamp" in df.columns:
            from_dt = pd.Timestamp(self.from_date.date().toPyDate())
            to_dt   = pd.Timestamp(self.to_date.date().toPyDate()) + pd.Timedelta(days=1)
            df["_ts"] = parse_datetime(df["timestamp"])
            df = df[(df["_ts"] >= from_dt) & (df["_ts"] < to_dt)].drop(columns=["_ts"])

        sel = self.status_cl.checked_texts()
        if sel and "status" in df.columns:
            df = df[df["status"].isin(sel)]

        sel = self.cat_cl.checked_texts()
        if sel and "category" in df.columns:
            df = df[df["category"].isin(sel)]

        sel = self.prio_cl.checked_texts()
        if sel and "priority" in df.columns:
            df = df[df["priority"].isin(sel)]

        return df

    def _update_preview(self):
        n    = len(self._filtered())
        cols = len(self.col_cl.checked_texts())
        self.preview_lbl.setText(
            f"✅  Records matching filters: {n}  ·  Columns selected: {cols}  "
            f"(total records in DB: {len(self.df)})"
        )

    def _do_export(self):
        df = self._filtered()
        if df.empty:
            QMessageBox.warning(self, "No Data", "No records match the selected filters.")
            return
        cols = self.col_cl.checked_texts()
        cols = [c for c in cols if c in df.columns]
        if not cols:
            QMessageBox.warning(self, "No Columns", "Select at least one column to export.")
            return
        fmt = self.fmt_combo.currentText()
        if "Excel" in fmt:
            self._excel(df, cols)
        elif "CSV" in fmt:
            self._csv(df, cols)
        else:
            self._html(df)

    # ── Excel ─────────────────────────────────────────────────────────────────
    def _excel(self, df: pd.DataFrame, cols: list):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Excel",
            f"{self.prefix}_Maintenance_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx",
            "Excel Files (*.xlsx)",
        )
        if not path:
            return
        try:
            def cnt(col, val):
                return len(df[df[col] == val]) if col in df.columns else 0

            with pd.ExcelWriter(path, engine="openpyxl") as xw:
                summary = pd.DataFrame({
                    "Metric": [
                        "Total Tickets", "Open", "In Progress", "Awaiting Response",
                        "Resolved", "Closed", "SLA Breaches",
                        "Urgent", "High", "Medium", "Low",
                    ],
                    "Count": [
                        len(df),
                        cnt("status", "Open"), cnt("status", "In Progress"),
                        cnt("status", "Awaiting Response"), cnt("status", "Resolved"),
                        cnt("status", "Closed"),
                        len(df[df["sla_breach"] == 1]) if "sla_breach" in df.columns else 0,
                        cnt("priority", "Urgent"), cnt("priority", "High"),
                        cnt("priority", "Medium"), cnt("priority", "Low"),
                    ],
                })
                summary.to_excel(xw, sheet_name="Summary", index=False)
                df[cols].to_excel(xw, sheet_name="All Tickets", index=False)

                if "status" in df.columns:
                    for status in sorted(df["status"].dropna().unique()):
                        sub = df[df["status"] == status][[c for c in cols if c in df.columns]]
                        sub.to_excel(xw, sheet_name=str(status)[:31], index=False)

                if "category" in df.columns:
                    cat_grp = (
                        df.groupby("category")
                        .agg(
                            Total=("ticket_id", "count"),
                            Open=("status", lambda x: (x == "Open").sum()),
                            InProgress=("status", lambda x: (x == "In Progress").sum()),
                            Resolved=("status", lambda x: (x == "Resolved").sum()),
                            Closed=("status", lambda x: (x == "Closed").sum()),
                            SLA_Breaches=("sla_breach", "sum"),
                        )
                        .reset_index()
                    )
                    cat_grp.to_excel(xw, sheet_name="By Category", index=False)

                if "sub_category" in df.columns:
                    sub_grp = (
                        df.groupby(["category", "sub_category"])
                        .agg(Count=("ticket_id", "count"), SLA_Breaches=("sla_breach", "sum"))
                        .reset_index()
                        .sort_values("Count", ascending=False)
                    )
                    sub_grp.to_excel(xw, sheet_name="By Sub-Category", index=False)

                if "timestamp" in df.columns:
                    df_t = df.copy()
                    df_t["_ts"] = parse_datetime(df_t["timestamp"])
                    df_t["Week"] = df_t["_ts"].dt.to_period("W").astype(str)
                    weekly = df_t.groupby("Week").size().reset_index(name="Tickets Logged")
                    weekly.to_excel(xw, sheet_name="Weekly Trend", index=False)

                conn = get_db()
                audit = pd.read_sql_query(
                    "SELECT * FROM audit_log ORDER BY timestamp DESC", conn
                )
                conn.close()
                if not audit.empty:
                    tids = set(df["ticket_id"].tolist())
                    audit[audit["ticket_id"].isin(tids)].to_excel(
                        xw, sheet_name="Audit Log", index=False
                    )

            QMessageBox.information(self, "✅ Exported", f"Excel report saved:\n{path}")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    # ── CSV ───────────────────────────────────────────────────────────────────
    def _csv(self, df: pd.DataFrame, cols: list):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save CSV",
            f"{self.prefix}_Tickets_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            "CSV Files (*.csv)",
        )
        if not path:
            return
        try:
            df[cols].to_csv(path, index=False)
            QMessageBox.information(self, "✅ Exported", f"CSV saved:\n{path}")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    # ── HTML ──────────────────────────────────────────────────────────────────
    def _html(self, df: pd.DataFrame):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save HTML Report",
            f"{self.prefix}_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.html",
            "HTML Files (*.html)",
        )
        if not path:
            return
        try:
            def cnt(col, val):
                return len(df[df[col] == val]) if col in df.columns else 0

            show_cols = [c for c in [
                "ticket_id", "timestamp", "full_name", "department", "block",
                "specific_location", "priority", "category", "sub_category",
                "status", "assigned_to", "sla_breach",
            ] if c in df.columns]

            rows_html = ""
            for _, r in df[show_cols].iterrows():
                status   = str(r.get("status", ""))
                priority = str(r.get("priority", ""))
                sla      = str(r.get("sla_breach", "0"))
                bg = {"Open": "#fef3c7", "In Progress": "#e0f2fe",
                      "Resolved": "#dcfce7", "Closed": "#f1f5f9"}.get(status, "")
                cells = "".join(
                    (f'<td style="color:#dc2626;font-weight:bold">{r[col]}</td>'
                     if col == "priority" and priority == "Urgent"
                     else f'<td>{"⚠️ YES" if col == "sla_breach" and sla == "1" else r[col]}</td>')
                    for col in show_cols
                )
                rows_html += f'<tr style="background:{bg}">{cells}</tr>\n'

            headers = "".join(f"<th>{c.replace('_',' ').title()}</th>" for c in show_cols)
            date_range = (
                "All dates" if self.all_dates_chk.isChecked()
                else f"{self.from_date.date().toString('dd-MMM-yyyy')} to "
                     f"{self.to_date.date().toString('dd-MMM-yyyy')}"
            )
            sla_count = len(df[df["sla_breach"] == 1]) if "sla_breach" in df.columns else 0
            html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<title>School Maintenance Audit Report</title>
<style>
body{{font-family:Arial,sans-serif;margin:24px;color:#1e293b}}
h1{{color:#1e3a8a;border-bottom:2px solid #1e3a8a;padding-bottom:8px}}
.kpi-row{{display:flex;gap:16px;margin:16px 0;flex-wrap:wrap}}
.kpi{{border-radius:8px;padding:14px 24px;min-width:110px;text-align:center;color:#fff}}
.kpi .num{{font-size:28px;font-weight:bold}} .kpi .lbl{{font-size:12px;opacity:.85}}
.navy{{background:#1e3a8a}} .amber{{background:#d97706}} .blue{{background:#0284c7}}
.green{{background:#16a34a}} .red{{background:#dc2626}}
table{{border-collapse:collapse;width:100%;margin-top:16px;font-size:12px}}
th{{background:#1e293b;color:#fff;padding:8px;text-align:left;position:sticky;top:0}}
td{{border:1px solid #e2e8f0;padding:6px 8px}} tr:hover{{filter:brightness(0.95)}}
</style></head><body>
<h1>🏫 {self.prefix} — Facility Maintenance Audit Report</h1>
<p><b>Generated:</b> {datetime.now().strftime('%d %b %Y, %H:%M')} &nbsp;|&nbsp;
   <b>Date filter:</b> {date_range}</p>
<div class="kpi-row">
  <div class="kpi navy"><div class="num">{len(df)}</div><div class="lbl">Total</div></div>
  <div class="kpi amber"><div class="num">{cnt('status','Open')}</div><div class="lbl">Open</div></div>
  <div class="kpi blue"><div class="num">{cnt('status','In Progress')}</div><div class="lbl">In Progress</div></div>
  <div class="kpi green"><div class="num">{cnt('status','Resolved')}</div><div class="lbl">Resolved</div></div>
  <div class="kpi red"><div class="num">{sla_count}</div><div class="lbl">SLA Breaches</div></div>
</div>
<table><thead><tr>{headers}</tr></thead><tbody>{rows_html}</tbody></table>
</body></html>"""
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            webbrowser.open(f"file://{os.path.abspath(path)}")
            QMessageBox.information(self, "✅ Exported", f"HTML report opened in browser:\n{path}")
            self.accept()
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))


# ─────────────────────────────────────────────────────────────────────────────
# UPDATE STATUS DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class UpdateStatusDialog(QDialog):
    def __init__(self, ticket_data: dict, parent=None):
        super().__init__(parent)
        self.td = ticket_data
        self.setWindowTitle(f"Update — {ticket_data.get('ticket_id','')}")
        self.setMinimumWidth(620)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        td = self.td

        hdr = QLabel(
            f"<b>{td.get('ticket_id','')}</b>  ·  {td.get('full_name','')} "
            f"({td.get('department','')})  ·  Priority: <b>{td.get('priority','')}</b>"
        )
        hdr.setStyleSheet(
            "font-size:13px; padding:8px; background:#e0f2fe; border-radius:4px;"
        )
        layout.addWidget(hdr)

        info = QLabel(
            f"<b>Location:</b> {td.get('block','')} – {td.get('specific_location','')}<br>"
            f"<b>Issue:</b> {td.get('category','')} › {td.get('sub_category','')}<br>"
            f"<b>Description:</b> {td.get('description','')}"
        )
        info.setWordWrap(True)
        info.setStyleSheet("background:#f8fafc; padding:10px; border-radius:5px;")
        layout.addWidget(info)

        grid = QGridLayout()
        grid.addWidget(QLabel("Set Status:"), 0, 0)
        self.status_combo = QComboBox()
        self.status_combo.addItems(
            ["Open", "In Progress", "Awaiting Response", "Resolved", "Closed"]
        )
        self.status_combo.setCurrentText(str(td.get("status", "Open")))
        grid.addWidget(self.status_combo, 0, 1)
        grid.addWidget(QLabel("Assigned Technician:"), 1, 0)
        self.assigned_edit = QLineEdit(str(td.get("assigned_to") or ""))
        grid.addWidget(self.assigned_edit, 1, 1)
        layout.addLayout(grid)

        layout.addWidget(QLabel("Resolution / Admin Notes:"))
        self.notes_edit = QTextEdit()
        self.notes_edit.setMaximumHeight(90)
        self.notes_edit.setText(str(td.get("resolution_notes") or ""))
        layout.addWidget(self.notes_edit)

        self.email_chk = QCheckBox(
            "Send status notification email to respondent (uses saved template)"
        )
        self.email_chk.setChecked(True)
        layout.addWidget(self.email_chk)

        bl = QHBoxLayout()
        save = QPushButton("💾  Save Updates")
        save.setStyleSheet(
            "QPushButton{background:#2e7d32;color:white;font-weight:bold;padding:9px;border-radius:4px;}"
            "QPushButton:hover{background:#1b5e20;}"
        )
        save.clicked.connect(self._save)
        bl.addWidget(save)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        bl.addWidget(cancel)
        layout.addLayout(bl)

    def _save(self):
        new_status = self.status_combo.currentText()
        notes      = self.notes_edit.toPlainText().strip()
        assigned   = self.assigned_edit.text().strip()
        tid        = self.td.get("ticket_id", "")
        recipient  = self.td.get("verified_email") or self.td.get("submitter_email", "")

        flag_map = {
            "In Progress": "mail_initiated_sent",
            "Resolved":    "mail_resolved_sent",
            "Closed":      "mail_closed_sent",
        }
        flag = flag_map.get(new_status)
        update_ticket_in_db(tid, new_status, notes, assigned, flag)

        if self.email_chk.isChecked() and recipient:
            cfg  = load_settings()
            tmpl = cfg.get("templates", DEFAULT_TEMPLATES)
            tkey_map = {
                "In Progress": "initiated",
                "Resolved":    "resolved",
                "Closed":      "closed",
            }
            tkey = tkey_map.get(new_status, "")
            td_merged = {
                **self.td,
                "assigned_to":      assigned or "Facility Team",
                "resolution_notes": notes or "N/A",
            }
            if tkey:
                subj = render_template(
                    tmpl.get(f"{tkey}_subject", f"[{tid}] Status Update: {new_status}"),
                    td_merged,
                )
                body = render_template(
                    tmpl.get(f"{tkey}_body", f"Status updated to {new_status}."),
                    td_merged,
                )
            else:
                subj = f"[{tid}] Status Update: {new_status}"
                body = (
                    f"Hello {self.td.get('full_name','')},\n\n"
                    f"Your request ({tid}) status has been updated to: {new_status}\n\n"
                    f"Notes: {notes or 'N/A'}\n\nRegards,\nFacility Management Team"
                )
            ok, msg = send_smtp_email(recipient, subj, body, cfg)
            if ok:
                QMessageBox.information(self, "Saved", f"Updated & email sent to {recipient}.")
            else:
                QMessageBox.warning(self, "Saved (email failed)", f"DB saved. Email error: {msg}")
        else:
            QMessageBox.information(self, "Saved", "Ticket updated successfully.")
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
# TICKET DETAIL DIALOG  (read-only full view — double-click)
# ─────────────────────────────────────────────────────────────────────────────
class TicketDetailDialog(QDialog):
    def __init__(self, ticket_data: dict, parent=None):
        super().__init__(parent)
        self.td = ticket_data
        self.setWindowTitle(f"Ticket Detail — {ticket_data.get('ticket_id', '')}")
        self.setMinimumSize(720, 600)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        td = self.td

        prio = td.get("priority", "")
        pcolour = {
            "Urgent": "#dc2626", "High": "#ea580c",
            "Medium": "#0284c7", "Low": "#16a34a",
        }.get(prio, "#475569")
        hdr = QLabel(
            f"<b style='font-size:15px'>{td.get('ticket_id','')}</b>"
            f"  <span style='color:{pcolour};font-weight:bold'>[{prio}]</span>"
            f"  ·  Status: <b>{td.get('status','')}</b>"
        )
        hdr.setStyleSheet(
            f"background:#f0f9ff; padding:12px; "
            f"border-left:6px solid {pcolour}; border-radius:4px;"
        )
        layout.addWidget(hdr)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        fields = [
            ("Ticket ID",        "ticket_id"),
            ("Submitted",        "timestamp"),
            ("Full Name",        "full_name"),
            ("Designation",      "designation"),
            ("Employee Code",    "emp_code"),
            ("Department",       "department"),
            ("Verified Email",   "verified_email"),
            ("Submitter Email",  "submitter_email"),
            ("Block",            "block"),
            ("Room Type",        "room_type"),
            ("Specific Location","specific_location"),
            ("Priority",         "priority"),
            ("Category",         "category"),
            ("Sub-Category",     "sub_category"),
            ("Status",           "status"),
            ("Assigned To",      "assigned_to"),
            ("Last Updated",     "last_updated"),
            ("Resolution Date",  "resolution_date"),
            ("SLA Breach",       "sla_breach"),
        ]
        for i, (label, key) in enumerate(fields):
            row, col = divmod(i, 2)
            lbl = QLabel(f"<b>{label}:</b>")
            lbl.setAlignment(Qt.AlignRight | Qt.AlignTop)
            lbl.setMinimumWidth(130)
            val = QLabel(str(td.get(key) or "—"))
            val.setWordWrap(True)
            if key == "sla_breach" and str(td.get(key)) == "1":
                val.setText("⚠️ YES")
                val.setStyleSheet("color:#dc2626; font-weight:bold;")
            grid.addWidget(lbl, row, col * 2)
            grid.addWidget(val, row, col * 2 + 1)
        layout.addLayout(grid)

        layout.addWidget(QLabel("<b>Description:</b>"))
        desc = QPlainTextEdit(str(td.get("description") or ""))
        desc.setReadOnly(True)
        desc.setMaximumHeight(80)
        layout.addWidget(desc)

        layout.addWidget(QLabel("<b>Resolution Notes:</b>"))
        res = QPlainTextEdit(str(td.get("resolution_notes") or ""))
        res.setReadOnly(True)
        res.setMaximumHeight(60)
        layout.addWidget(res)

        close_btn = QPushButton("Close")
        close_btn.setStyleSheet("padding:8px 20px;")
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn, alignment=Qt.AlignRight)


# ─────────────────────────────────────────────────────────────────────────────
# MANUAL TICKET ENTRY DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class AddTicketDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Manual Ticket")
        self.setMinimumSize(640, 700)
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        layout = QFormLayout(inner)
        layout.setRowWrapPolicy(QFormLayout.WrapAllRows)
        layout.setSpacing(8)

        def fe(placeholder=""):
            e = QLineEdit()
            e.setPlaceholderText(placeholder)
            return e

        self.f_name     = fe("Full Name *")
        self.f_desig    = fe("Designation")
        self.f_emp      = fe("Employee Code")
        self.f_dept     = fe("Department")
        self.f_email    = fe("Email address (for notifications)")
        self.f_subject  = fe("Brief summary of the issue *")
        self.f_block    = fe("Block / Building name")
        self.f_room     = fe("Room Type")
        self.f_location = fe("Specific room / area")
        self.f_priority = QComboBox()
        self.f_priority.addItems(["Urgent", "High", "Medium", "Low"])
        self.f_priority.setCurrentText("Medium")
        self.f_category = fe("e.g. Electrical, Plumbing, Civil")
        self.f_subcat   = fe("Sub-category detail")
        self.f_desc     = QTextEdit()
        self.f_desc.setPlaceholderText("Detailed description of the issue…")
        self.f_desc.setMaximumHeight(100)

        layout.addRow("Full Name *",       self.f_name)
        layout.addRow("Designation",       self.f_desig)
        layout.addRow("Employee Code",     self.f_emp)
        layout.addRow("Department",        self.f_dept)
        layout.addRow("Email *",           self.f_email)
        layout.addRow("Subject *",         self.f_subject)
        layout.addRow("Block",             self.f_block)
        layout.addRow("Room Type",         self.f_room)
        layout.addRow("Specific Location", self.f_location)
        layout.addRow("Priority",          self.f_priority)
        layout.addRow("Category",          self.f_category)
        layout.addRow("Sub-Category",      self.f_subcat)
        layout.addRow("Description",       self.f_desc)

        inner.setLayout(layout)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        bl = QHBoxLayout()
        save = QPushButton("✅  Create Ticket")
        save.setStyleSheet(
            "QPushButton{background:#2e7d32;color:white;font-weight:bold;padding:10px 20px;border-radius:4px;}"
            "QPushButton:hover{background:#1b5e20;}"
        )
        save.clicked.connect(self._save)
        bl.addWidget(save)
        cancel = QPushButton("Cancel")
        cancel.setStyleSheet("padding:10px 14px;")
        cancel.clicked.connect(self.reject)
        bl.addWidget(cancel)
        bl.addStretch()
        outer.addLayout(bl)

    def _save(self):
        name  = self.f_name.text().strip()
        email = self.f_email.text().strip()
        subj  = self.f_subject.text().strip()
        if not name or not subj:
            QMessageBox.warning(self, "Required Fields", "Full Name and Subject are required.")
            return
        cfg  = load_settings()
        conn = get_db()
        tid  = generate_ticket_id(conn, cfg.get("school_prefix", "SCHOOL"))
        now  = datetime.now().isoformat()
        c = conn.cursor()
        c.execute(
            """INSERT INTO tickets (
                ticket_id, timestamp, verified_email, full_name, designation, emp_code, department,
                subject, block, room_type, specific_location, priority, category, sub_category,
                description, attachments, submitter_email, status, assigned_to, last_updated,
                resolution_notes, resolution_date, sla_breach, reply_count,
                mail_respondent_registered_sent, mail_admin_registered_sent,
                mail_initiated_sent, mail_resolved_sent, mail_closed_sent
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'','Open','',?,'','',0,0,0,0,0,0,0)""",
            (
                tid, now, email, name,
                self.f_desig.text().strip(), self.f_emp.text().strip(),
                self.f_dept.text().strip(), subj,
                self.f_block.text().strip(), self.f_room.text().strip(),
                self.f_location.text().strip(), self.f_priority.currentText(),
                self.f_category.text().strip(), self.f_subcat.text().strip(),
                self.f_desc.toPlainText().strip(), "", now,
            ),
        )
        c.execute(
            "INSERT INTO audit_log (timestamp,ticket_id,old_status,new_status,admin_note) "
            "VALUES (?,?,'New','Open','Manually created by admin')",
            (now, tid),
        )
        conn.commit()
        conn.close()

        if email:
            td = {
                "ticket_id": tid, "full_name": name, "subject": subj,
                "block": self.f_block.text().strip(),
                "specific_location": self.f_location.text().strip(),
                "priority": self.f_priority.currentText(),
            }
            tmpl  = cfg.get("templates", DEFAULT_TEMPLATES)
            subj_t = render_template(tmpl.get("respondent_registered_subject", ""), td)
            body_t = render_template(tmpl.get("respondent_registered_body", ""), td)
            send_smtp_email(email, subj_t, body_t, cfg)

        QMessageBox.information(self, "✅ Created", f"Ticket {tid} created successfully.")
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
# BULK UPDATE DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class BulkUpdateDialog(QDialog):
    def __init__(self, ticket_ids: list, parent=None):
        super().__init__(parent)
        self.ticket_ids = ticket_ids
        self.setWindowTitle(f"Bulk Update — {len(ticket_ids)} Tickets")
        self.setMinimumWidth(460)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        id_preview = ", ".join(self.ticket_ids[:8]) + ("…" if len(self.ticket_ids) > 8 else "")
        layout.addWidget(QLabel(
            f"<b>Updating {len(self.ticket_ids)} selected ticket(s):</b><br>"
            f"<span style='color:#64748b;font-size:11px'>{id_preview}</span>"
        ))

        grid = QGridLayout()
        grid.addWidget(QLabel("Set Status:"), 0, 0)
        self.status_combo = QComboBox()
        self.status_combo.addItems(
            ["— no change —", "Open", "In Progress", "Awaiting Response", "Resolved", "Closed"]
        )
        grid.addWidget(self.status_combo, 0, 1)
        grid.addWidget(QLabel("Assign To:"), 1, 0)
        self.assign_edit = QLineEdit()
        self.assign_edit.setPlaceholderText("Leave blank to keep existing")
        grid.addWidget(self.assign_edit, 1, 1)
        layout.addLayout(grid)

        layout.addWidget(QLabel("Batch Note (appended to resolution notes):"))
        self.note_edit = QTextEdit()
        self.note_edit.setMaximumHeight(70)
        layout.addWidget(self.note_edit)

        bl = QHBoxLayout()
        save = QPushButton("💾  Apply to All")
        save.setStyleSheet(
            "QPushButton{background:#0284c7;color:white;font-weight:bold;padding:9px;border-radius:4px;}"
            "QPushButton:hover{background:#0369a1;}"
        )
        save.clicked.connect(self._apply)
        bl.addWidget(save)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        bl.addWidget(cancel)
        layout.addLayout(bl)

    def _apply(self):
        new_status = self.status_combo.currentText()
        assigned   = self.assign_edit.text().strip()
        note       = self.note_edit.toPlainText().strip()
        if new_status == "— no change —" and not assigned and not note:
            QMessageBox.warning(self, "Nothing to do", "Select a status, assignee, or note.")
            return
        conn = get_db()
        c    = conn.cursor()
        now  = datetime.now().isoformat()
        for tid in self.ticket_ids:
            c.execute(
                "SELECT status, assigned_to, resolution_notes FROM tickets WHERE ticket_id=?",
                (tid,),
            )
            row = c.fetchone()
            if not row:
                continue
            cur_status, cur_assigned, cur_notes = row
            apply_status = new_status if new_status != "— no change —" else cur_status
            apply_assign = assigned if assigned else cur_assigned
            apply_notes  = (cur_notes or "") + (f"\n[Batch] {note}" if note else "")
            res_date     = now if apply_status in ("Resolved", "Closed") else ""
            c.execute(
                "UPDATE tickets SET status=?,assigned_to=?,resolution_notes=?,"
                "last_updated=?,resolution_date=? WHERE ticket_id=?",
                (apply_status, apply_assign, apply_notes.strip(), now, res_date, tid),
            )
            c.execute(
                "INSERT INTO audit_log (timestamp,ticket_id,old_status,new_status,admin_note) "
                "VALUES (?,?,?,?,?)",
                (now, tid, cur_status, apply_status, f"[BULK] {note}" if note else "Bulk update"),
            )
        conn.commit()
        conn.close()
        QMessageBox.information(self, "✅ Done", f"{len(self.ticket_ids)} tickets updated.")
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
# BACKGROUND FETCHER THREAD
# ─────────────────────────────────────────────────────────────────────────────
class FetcherThread(QThread):
    log_signal     = pyqtSignal(str)
    refresh_signal = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._running = True

    def stop(self):
        self._running = False

    def _log(self, msg: str):
        self.log_signal.emit(f"[{datetime.now().strftime('%H:%M:%S')}]  {msg}")

    def run(self):
        last_hourly = None
        while self._running:
            cfg = load_settings()
            self._process(cfg)
            now = datetime.now()
            if not last_hourly or (now - last_hourly).total_seconds() >= 3600:
                self._hourly(cfg)
                last_hourly = now
            interval = cfg.get("poll_interval", 10)
            for _ in range(interval * 10):
                if not self._running:
                    return
                time.sleep(0.1)

    def _process(self, cfg: dict):
        url    = cfg.get("csv_url", "")
        prefix = cfg.get("school_prefix", "SCHOOL")
        if not url:
            return
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            df = pd.read_csv(io.StringIO(resp.text))
        except Exception as e:
            self._log(f"❌ CSV fetch error: {e}")
            return

        if df.empty:
            return
        last_idx = get_last_processed()
        total    = len(df)
        if last_idx >= total - 1:
            return

        new_count = total - 1 - last_idx
        self._log(f"📥 {new_count} new submission(s) detected.")
        conn = get_db()
        tmpl = cfg.get("templates", DEFAULT_TEMPLATES)

        for idx in range(last_idx + 1, total):
            row               = df.iloc[idx]
            timestamp         = safe_get(row, 0, datetime.now().isoformat())
            verified_email    = safe_get(row, 1)
            full_name         = safe_get(row, 2, "Anonymous")
            designation       = safe_get(row, 3)
            emp_code          = safe_get(row, 4)
            department        = safe_get(row, 5)
            subject           = safe_get(row, 6, "No Subject")
            block             = safe_get(row, 7)
            specific_location = safe_get(row, 8)
            room_type         = safe_get(row, 9)
            priority          = safe_get(row, 10, "Medium")
            category          = safe_get(row, 11)
            sub_category      = next(
                (safe_get(row, i) for i in range(12, 17) if safe_get(row, i)), ""
            )
            description     = safe_get(row, 17)
            attachments     = safe_get(row, 18)
            submitter_email = safe_get(row, 19)
            primary_email   = verified_email or submitter_email
            ticket_id       = generate_ticket_id(conn, prefix)

            td = {
                "ticket_id": ticket_id, "full_name": full_name, "designation": designation,
                "emp_code": emp_code, "department": department, "subject": subject,
                "block": block, "specific_location": specific_location, "priority": priority,
                "category": category, "sub_category": sub_category, "description": description,
                "verified_email": verified_email,
            }

            c = conn.cursor()
            c.execute(
                """INSERT INTO tickets (
                    ticket_id, timestamp, verified_email, full_name, designation, emp_code,
                    department, subject, block, room_type, specific_location, priority,
                    category, sub_category, description, attachments, submitter_email,
                    status, assigned_to, last_updated, resolution_notes, resolution_date,
                    sla_breach, reply_count,
                    mail_respondent_registered_sent, mail_admin_registered_sent,
                    mail_initiated_sent, mail_resolved_sent, mail_closed_sent
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'Open','',?,'','',0,0,0,0,0,0,0)""",
                (
                    ticket_id, timestamp, verified_email, full_name, designation, emp_code,
                    department, subject, block, room_type, specific_location, priority,
                    category, sub_category, description, attachments, submitter_email,
                    datetime.now().isoformat(),
                ),
            )
            c.execute(
                "INSERT INTO audit_log (timestamp,ticket_id,old_status,new_status,admin_note) "
                "VALUES (?,?,'New','Open','Auto-ingested from Google Form')",
                (datetime.now().isoformat(), ticket_id),
            )
            conn.commit()

            if primary_email:
                subj_t = render_template(tmpl.get("respondent_registered_subject", ""), td)
                body_t = render_template(tmpl.get("respondent_registered_body", ""), td)
                ok, _  = send_smtp_email(primary_email, subj_t, body_t, cfg)
                if ok:
                    c.execute(
                        "UPDATE tickets SET mail_respondent_registered_sent=1 WHERE ticket_id=?",
                        (ticket_id,),
                    )
                    conn.commit()

            admin = cfg.get("admin_email", "")
            if admin:
                subj_a = render_template(tmpl.get("admin_alert_subject", ""), td)
                body_a = render_template(tmpl.get("admin_alert_body", ""), td)
                ok, _  = send_smtp_email(admin, subj_a, body_a, cfg)
                if ok:
                    c.execute(
                        "UPDATE tickets SET mail_admin_registered_sent=1 WHERE ticket_id=?",
                        (ticket_id,),
                    )
                    conn.commit()

            set_last_processed(idx)
            self._log(f"✅ {ticket_id} ingested — {full_name} ({priority})")

        conn.close()
        if new_count > 0:
            self.refresh_signal.emit()

    def _hourly(self, cfg: dict):
        conn = get_db()
        c    = conn.cursor()
        now  = datetime.now()
        sla_map     = cfg.get("sla", DEFAULT_SETTINGS["sla"])
        admin_email = cfg.get("admin_email", "")

        c.execute(
            "SELECT ticket_id,timestamp,priority FROM tickets "
            "WHERE status IN ('Open','In Progress') AND (sla_breach IS NULL OR sla_breach=0)"
        )
        for tid, ts_str, priority in c.fetchall():
            try:
                submitted = parse_datetime(pd.Series([ts_str])).iloc[0].to_pydatetime()
                if submitted.tzinfo:
                    submitted = submitted.replace(tzinfo=None)
            except Exception:
                submitted = now
            hours     = (now - submitted).total_seconds() / 3600
            threshold = sla_map.get(priority or "Medium", 72)
            if hours > threshold:
                c.execute("UPDATE tickets SET sla_breach=1 WHERE ticket_id=?", (tid,))
                if admin_email:
                    send_smtp_email(
                        admin_email,
                        f"[SLA BREACH] {tid} Unresolved",
                        f"Ticket {tid} ({(priority or 'UNKNOWN').upper()}) "
                        f"has exceeded its {threshold}h SLA limit.",
                        cfg,
                    )
                self._log(f"⚠️  SLA breach flagged: {tid}")

        c.execute("DELETE FROM analytics_cache")
        c.execute("SELECT category, COUNT(*) FROM tickets GROUP BY category")
        for cat, cnt_val in c.fetchall():
            if cat:
                c.execute(
                    "INSERT INTO analytics_cache VALUES (?,?,?)",
                    (f"Cat_{cat}", str(cnt_val), now.isoformat()),
                )
        conn.commit()
        conn.close()
        self._log("🔄 Hourly SLA check & analytics cache refreshed.")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN WINDOW
# ─────────────────────────────────────────────────────────────────────────────
PALETTE = [
    "#4f46e5", "#0284c7", "#16a34a", "#d97706", "#dc2626",
    "#7c3aed", "#0891b2", "#65a30d", "#ea580c", "#db2777",
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_settings()
        self.setWindowTitle(f"{self.cfg.get('school_prefix', 'SCHOOL')} — Facility Command Centre v1")
        self.setGeometry(50, 50, 1440, 880)
        self.setMinimumSize(1200, 800)
        self.df = pd.DataFrame()
        self._analytics_from = QDate.currentDate().addDays(-90)
        self._analytics_to   = QDate.currentDate()
        self._analytics_gran = "Week"

        # Dynamic window/taskbar icon, sourced from Settings → Appearance
        self._update_app_icon()

        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self._build_header(outer_layout)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("mainTabs")
        outer_layout.addWidget(self.tabs)

        self._build_tickets_tab()
        self._build_analytics_tab()
        self._build_email_tab()
        self._build_settings_tab()
        self._build_daemon_tab()

        self.fetcher = FetcherThread()
        self.fetcher.log_signal.connect(self._daemon_log)
        self.fetcher.refresh_signal.connect(self.refresh_all)
        self.fetcher.start()

        self.refresh_all()

    def closeEvent(self, event):
        self.fetcher.stop()
        self.fetcher.wait(3000)
        super().closeEvent(event)

    # ─────────────────────────────────────────────────────────────────────────
    # BRANDED HEADER  (logo, title, quick Refresh / Export)
    # ─────────────────────────────────────────────────────────────────────────
    def _build_header(self, parent_layout):
        header_frame = QFrame()
        header_frame.setStyleSheet(
            "background-color: #ffffff; border-bottom: 2px solid #e2e8f0; padding: 10px;"
        )
        header_layout = QHBoxLayout(header_frame)

        self.logo_label = QLabel()
        self._update_header_logo()
        header_layout.addWidget(self.logo_label)

        title_lbl = QLabel("Facility Command Centre")
        title_lbl.setStyleSheet(
            "font-size: 22px; font-weight: bold; color: #1e3a8a; margin-left: 15px;"
        )
        header_layout.addWidget(title_lbl)
        header_layout.addStretch()

        header_refresh_btn = QPushButton("🔄  Refresh Data")
        header_refresh_btn.clicked.connect(self.refresh_all)
        header_export_btn = QPushButton("📥  Export")
        header_export_btn.clicked.connect(self._open_export)

        header_layout.addWidget(header_refresh_btn)
        header_layout.addWidget(header_export_btn)

        parent_layout.addWidget(header_frame)

    def _update_app_icon(self):
        logo_path = self.cfg.get("logo_path", "")
        if logo_path and os.path.exists(logo_path):
            QApplication.instance().setWindowIcon(QIcon(logo_path))

    def _update_header_logo(self):
        logo_path = self.cfg.get("logo_path", "")
        if logo_path and os.path.exists(logo_path):
            pixmap = QPixmap(logo_path)
            self.logo_label.setPixmap(pixmap.scaledToHeight(48, Qt.SmoothTransformation))
        else:
            self.logo_label.setText(
                f"<b style='color:#1e3a8a;font-size:16px;'>"
                f"{self.cfg.get('school_prefix', 'SCHOOL')}</b>"
            )

    def _browse_logo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Logo Image", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if path:
            self.logo_path_edit.setText(path)

    def _save_appearance_settings(self):
        s = load_settings()
        s["logo_path"] = self.logo_path_edit.text().strip()
        save_settings(s)
        self.cfg = s
        self._update_app_icon()
        self._update_header_logo()
        QMessageBox.information(self, "✅ Saved", "Logo updated and applied.")

    # ─────────────────────────────────────────────────────────────────────────
    # TAB 1 — TICKETS
    # ─────────────────────────────────────────────────────────────────────────
    def _build_tickets_tab(self):
        tab = QWidget()
        self.tabs.addTab(tab, "📋  Ticket Operations")
        layout = QVBoxLayout(tab)
        layout.setSpacing(8)

        # KPI cards
        cards = QHBoxLayout()
        cards.setSpacing(10)
        self.card_total = self._kpi("Total Logged",   "0", "#334155")
        self.card_open  = self._kpi("Pending / Open", "0", "#d97706")
        self.card_prog  = self._kpi("In Progress",    "0", "#0284c7")
        self.card_res   = self._kpi("Resolved",       "0", "#16a34a")
        self.card_sla   = self._kpi("SLA Breaches",   "0", "#dc2626")
        for c in (self.card_total, self.card_open, self.card_prog, self.card_res, self.card_sla):
            cards.addWidget(c)
        layout.addLayout(cards)

        # Toolbar
        tb = QHBoxLayout()
        ref = QPushButton("🔄  Refresh")
        ref.setStyleSheet(
            "QPushButton{padding:6px 14px;border:1px solid #94a3b8;border-radius:4px;}"
            "QPushButton:hover{background:#e0f2fe;}"
        )
        ref.clicked.connect(self.refresh_all)
        tb.addWidget(ref)

        add_btn = QPushButton("➕  Add Ticket")
        add_btn.setStyleSheet(
            "QPushButton{background:#16a34a;color:white;font-weight:bold;padding:6px 14px;border-radius:4px;}"
            "QPushButton:hover{background:#15803d;}"
        )
        add_btn.clicked.connect(self._add_ticket)
        tb.addWidget(add_btn)

        tb.addSpacing(8)
        tb.addWidget(QLabel("Status:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(
            ["All Statuses", "Open", "In Progress", "Awaiting Response", "Resolved", "Closed"]
        )
        self.status_filter.currentTextChanged.connect(self._apply_filters)
        tb.addWidget(self.status_filter)

        tb.addWidget(QLabel("Category:"))
        self.cat_filter = QComboBox()
        self.cat_filter.addItem("All Categories")
        self.cat_filter.currentTextChanged.connect(self._apply_filters)
        tb.addWidget(self.cat_filter)

        tb.addWidget(QLabel("Priority:"))
        self.prio_filter = QComboBox()
        self.prio_filter.addItems(["All Priorities", "Urgent", "High", "Medium", "Low"])
        self.prio_filter.currentTextChanged.connect(self._apply_filters)
        tb.addWidget(self.prio_filter)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search ID / name / email / location…")
        self.search_input.setMinimumWidth(240)
        self.search_input.textChanged.connect(self._apply_filters)
        tb.addWidget(self.search_input)

        exp_btn = QPushButton("📥  Export…")
        exp_btn.setStyleSheet(
            "QPushButton{background:#4f46e5;color:white;font-weight:bold;padding:6px 16px;border-radius:4px;}"
            "QPushButton:hover{background:#4338ca;}"
        )
        exp_btn.clicked.connect(self._open_export)
        tb.addWidget(exp_btn)
        layout.addLayout(tb)

        # Table
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.ExtendedSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.cellDoubleClicked.connect(self._open_detail_dialog)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(
            "QTableWidget{gridline-color:#e2e8f0;}"
            "QHeaderView::section{background:#1e293b;color:white;padding:6px;font-weight:bold;}"
            "QTableWidget::item{padding:4px;}"
        )
        layout.addWidget(self.table)

        # Action bar
        ab = QHBoxLayout()
        upd = QPushButton("✏️  Update Selected")
        upd.setStyleSheet(
            "QPushButton{background:#0284c7;color:white;font-weight:bold;padding:8px 18px;border-radius:4px;}"
            "QPushButton:hover{background:#0369a1;}"
        )
        upd.clicked.connect(self._update_selected)
        ab.addWidget(upd)

        bulk_btn = QPushButton("⚡  Bulk Update")
        bulk_btn.setStyleSheet(
            "QPushButton{background:#7c3aed;color:white;font-weight:bold;padding:8px 18px;border-radius:4px;}"
            "QPushButton:hover{background:#6d28d9;}"
        )
        bulk_btn.clicked.connect(self._bulk_update)
        ab.addWidget(bulk_btn)

        email_btn = QPushButton("✉️  Dispatch Email")
        email_btn.setStyleSheet(
            "QPushButton{background:#0d9488;color:white;font-weight:bold;padding:8px 18px;border-radius:4px;}"
            "QPushButton:hover{background:#0f766e;}"
        )
        email_btn.clicked.connect(self._jump_to_email)
        ab.addWidget(email_btn)

        sel_lbl = QLabel(
            "💡  Double-click row for full detail  ·  Ctrl+Click / Shift+Click for multi-select"
        )
        sel_lbl.setStyleSheet("color:#64748b; font-size:11px;")
        ab.addWidget(sel_lbl)
        ab.addStretch()
        layout.addLayout(ab)

    def _kpi(self, title, val, bg):
        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame{{background:{bg};color:white;border-radius:10px;"
            f"padding:10px;min-width:140px;max-width:200px;}}"
        )
        vb = QVBoxLayout(frame)
        vb.setSpacing(2)
        lbl_t = QLabel(title)
        lbl_t.setFont(QFont("Arial", 9))
        lbl_t.setStyleSheet("color:rgba(255,255,255,0.85);")
        lbl_v = QLabel(val)
        lbl_v.setFont(QFont("Arial", 24, QFont.Bold))
        lbl_v.setObjectName("kpi_val")
        vb.addWidget(lbl_t)
        vb.addWidget(lbl_v)
        return frame

    def _set_kpi(self, card, val):
        lbl = card.findChild(QLabel, "kpi_val")
        if lbl:
            lbl.setText(str(val))

    # ─────────────────────────────────────────────────────────────────────────
    # TAB 2 — ANALYTICS
    # ─────────────────────────────────────────────────────────────────────────
    def _build_analytics_tab(self):
        tab = QWidget()
        self.tabs.addTab(tab, "📊  Analytics")
        layout = QVBoxLayout(tab)
        layout.setSpacing(8)

        # Timeline filter bar
        ctrl_grp = QGroupBox("📅  Analytics Date Filter & Granularity")
        ctrl_grp.setStyleSheet("QGroupBox{font-weight:bold;}")
        ctrl_hl  = QHBoxLayout(ctrl_grp)
        ctrl_hl.setSpacing(6)

        for label, days in [("7d", 7), ("30d", 30), ("90d", 90), ("1yr", 365)]:
            btn = QPushButton(label)
            btn.setMaximumWidth(50)
            btn.setStyleSheet(
                "QPushButton{font-size:11px;padding:4px 6px;"
                "border:1px solid #94a3b8;border-radius:3px;}"
                "QPushButton:hover{background:#e0f2fe;}"
            )
            btn.clicked.connect(lambda _, d=days: self._set_analytics_range(d))
            ctrl_hl.addWidget(btn)

        btn_all = QPushButton("All")
        btn_all.setMaximumWidth(40)
        btn_all.setStyleSheet(
            "QPushButton{font-size:11px;padding:4px;border:1px solid #94a3b8;border-radius:3px;}"
            "QPushButton:hover{background:#e0f2fe;}"
        )
        btn_all.clicked.connect(lambda: self._set_analytics_range(None))
        ctrl_hl.addWidget(btn_all)

        ctrl_hl.addWidget(QLabel("From:"))
        self.an_from = QDateEdit(self._analytics_from)
        self.an_from.setCalendarPopup(True)
        self.an_from.setMaximumWidth(120)
        ctrl_hl.addWidget(self.an_from)
        ctrl_hl.addWidget(QLabel("To:"))
        self.an_to = QDateEdit(self._analytics_to)
        self.an_to.setCalendarPopup(True)
        self.an_to.setMaximumWidth(120)
        ctrl_hl.addWidget(self.an_to)

        ctrl_hl.addWidget(QLabel("Granularity:"))
        self.gran_combo = QComboBox()
        self.gran_combo.addItems(["Day", "Week", "Month"])
        self.gran_combo.setCurrentText("Week")
        self.gran_combo.setMaximumWidth(90)
        ctrl_hl.addWidget(self.gran_combo)

        ctrl_hl.addWidget(QLabel("Timeline Metric:"))
        self.metric_combo = QComboBox()
        self.metric_combo.addItems(["Tickets Logged", "Open", "Resolved", "SLA Breaches"])
        self.metric_combo.setMaximumWidth(140)
        ctrl_hl.addWidget(self.metric_combo)

        apply_btn = QPushButton("🔄  Refresh Charts")
        apply_btn.setStyleSheet(
            "QPushButton{background:#4f46e5;color:white;font-weight:bold;"
            "padding:6px 14px;border-radius:4px;}"
            "QPushButton:hover{background:#4338ca;}"
        )
        apply_btn.clicked.connect(self._render_charts)
        ctrl_hl.addWidget(apply_btn)
        ctrl_hl.addStretch()
        layout.addWidget(ctrl_grp)

        # Chart sub-tabs
        self.an_tabs = QTabWidget()
        self.an_tabs.setObjectName("analyticsTabs")
        layout.addWidget(self.an_tabs)

        def add_canvas(title, nrows=1, ncols=2):
            w  = QWidget()
            vb = QVBoxLayout(w)
            # Create Figure with a good default size — don't pass figsize to subplots()
            fig    = Figure(figsize=(13, 5))
            canvas = FigureCanvas(fig)
            canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            vb.addWidget(canvas)
            self.an_tabs.addTab(w, title)
            return fig, canvas

        self.fig_ov,   self.canvas_ov   = add_canvas("Overview")
        self.fig_cat,  self.canvas_cat  = add_canvas("Category Breakdown")
        self.fig_tr,   self.canvas_tr   = add_canvas("Timeline")
        self.fig_sla,  self.canvas_sla  = add_canvas("SLA & Resolution")
        self.fig_heat, self.canvas_heat = add_canvas("Submission Heatmap")

        # Audit log in SLA tab
        sla_tab = self.an_tabs.widget(3)
        self.audit_table = QTableWidget()
        self.audit_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.audit_table.setMaximumHeight(200)
        self.audit_table.setStyleSheet(
            "QHeaderView::section{background:#1e293b;color:white;padding:5px;font-weight:bold;}"
        )
        sla_tab.layout().addWidget(QLabel("<b>Recent Audit Log (last 80 entries)</b>"))
        sla_tab.layout().addWidget(self.audit_table)

    def _set_analytics_range(self, days):
        if days is None:
            self.an_from.setDate(QDate(2020, 1, 1))
        else:
            self.an_from.setDate(QDate.currentDate().addDays(-days))
        self.an_to.setDate(QDate.currentDate())
        self._render_charts()

    # ─────────────────────────────────────────────────────────────────────────
    # TAB 3 — EMAIL DISPATCHER
    # ─────────────────────────────────────────────────────────────────────────
    def _build_email_tab(self):
        tab = QWidget()
        self.tabs.addTab(tab, "✉️  Email Dispatcher")
        layout = QVBoxLayout(tab)

        grp  = QGroupBox("Integrated Notification Dispatcher")
        grp.setStyleSheet("QGroupBox{font-weight:bold;font-size:12px;}")
        grid = QGridLayout(grp)
        grid.setSpacing(10)

        grid.addWidget(QLabel("Select Ticket:"), 0, 0)
        self.em_ticket_combo = QComboBox()
        self.em_ticket_combo.setMinimumWidth(400)
        self.em_ticket_combo.currentIndexChanged.connect(self._populate_email_template)
        grid.addWidget(self.em_ticket_combo, 0, 1)

        grid.addWidget(QLabel("Recipient Email:"), 1, 0)
        self.em_to = QLineEdit()
        grid.addWidget(self.em_to, 1, 1)

        grid.addWidget(QLabel("Template:"), 2, 0)
        self.em_template = QComboBox()
        self.em_template.addItems([
            "Custom Message",
            "Initiated / Work In Progress",
            "Resolved & Closed",
            "Ticket Closed",
            "Information Needed from Submitter",
        ])
        self.em_template.currentTextChanged.connect(self._populate_email_template)
        grid.addWidget(self.em_template, 2, 1)

        grid.addWidget(QLabel("Subject:"), 3, 0)
        self.em_subject = QLineEdit()
        grid.addWidget(self.em_subject, 3, 1)

        grid.addWidget(QLabel("Body:"), 4, 0)
        self.em_body = QTextEdit()
        self.em_body.setMinimumHeight(200)
        grid.addWidget(self.em_body, 4, 1)

        send_btn = QPushButton("🚀  Send Email Now")
        send_btn.setStyleSheet(
            "QPushButton{background:#2563eb;color:white;font-weight:bold;"
            "font-size:13px;padding:10px 20px;border-radius:5px;}"
            "QPushButton:hover{background:#1d4ed8;}"
        )
        send_btn.clicked.connect(self._dispatch_email)
        grid.addWidget(send_btn, 5, 1)

        layout.addWidget(grp)
        layout.addWidget(QLabel(
            "ℹ️  Templates are loaded from Settings → Email Templates. "
            "Edit them there to customise pre-filled subject lines and bodies.",
            styleSheet="color:#64748b; font-size:11px; padding:4px;"
        ))

    # ─────────────────────────────────────────────────────────────────────────
    # TAB 4 — SETTINGS  (sub-tabbed)
    # ─────────────────────────────────────────────────────────────────────────
    def _build_settings_tab(self):
        tab = QWidget()
        self.tabs.addTab(tab, "⚙️  Settings")
        outer = QVBoxLayout(tab)

        inner_tabs = QTabWidget()
        inner_tabs.setStyleSheet("QTabBar::tab{padding:6px 14px;}")
        outer.addWidget(inner_tabs)

        # ── Sub-tab: Appearance ────────────────────────────────────────────────
        ap = QWidget()
        inner_tabs.addTab(ap, "🖼️  Appearance")
        ap_layout = QVBoxLayout(ap)
        ap_layout.setSpacing(10)
        ap_group = QGroupBox("Branding & Logo")
        ap_group.setStyleSheet("QGroupBox{font-weight:bold;}")
        ap_form = QFormLayout(ap_group)

        self.logo_path_edit = QLineEdit(self.cfg.get("logo_path", ""))
        self.logo_path_edit.setReadOnly(True)
        logo_row = QHBoxLayout()
        logo_row.addWidget(self.logo_path_edit)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_logo)
        logo_row.addWidget(browse_btn)
        ap_form.addRow("School Logo:", logo_row)

        save_logo_btn = QPushButton("💾  Save & Apply Logo")
        save_logo_btn.setStyleSheet(
            "QPushButton{background:#10b981;color:white;font-weight:bold;"
            "padding:8px 16px;border-radius:4px;}"
            "QPushButton:hover{background:#059669;}"
        )
        save_logo_btn.clicked.connect(self._save_appearance_settings)

        ap_note = QLabel(
            "ℹ️  This logo appears in the header bar and as the window/taskbar icon. "
            "Applied immediately on save — no restart needed."
        )
        ap_note.setWordWrap(True)
        ap_note.setStyleSheet("color:#64748b; font-size:11px;")

        ap_layout.addWidget(ap_group)
        ap_layout.addWidget(save_logo_btn, alignment=Qt.AlignLeft)
        ap_layout.addWidget(ap_note)
        ap_layout.addStretch()

        # ── Sub-tab: Email Config ─────────────────────────────────────────────
        ec = QWidget()
        inner_tabs.addTab(ec, "📧  Email Config")
        ec_layout = QVBoxLayout(ec)
        ec_layout.setSpacing(10)
        eg = QGroupBox("Gmail SMTP Configuration")
        eg.setStyleSheet("QGroupBox{font-weight:bold;}")
        ef = QFormLayout(eg)
        ef.setSpacing(8)

        self.s_sender_email    = QLineEdit()
        self.s_sender_password = QLineEdit()
        self.s_sender_password.setEchoMode(QLineEdit.Password)
        self.s_admin_email     = QLineEdit()

        ef.addRow("Sender Gmail Address:", self.s_sender_email)
        ef.addRow("Gmail App Password:",   self.s_sender_password)

        pwd_row = QHBoxLayout()
        tog = QPushButton("👁  Show / Hide")
        tog.setMaximumWidth(120)
        tog.setStyleSheet(
            "QPushButton{padding:4px 8px;border:1px solid #94a3b8;border-radius:3px;}"
        )
        tog.clicked.connect(lambda: self.s_sender_password.setEchoMode(
            QLineEdit.Normal
            if self.s_sender_password.echoMode() == QLineEdit.Password
            else QLineEdit.Password
        ))
        pwd_row.addWidget(tog)
        pwd_row.addStretch()
        ef.addRow("", pwd_row)
        ef.addRow("Admin Alert Email:", self.s_admin_email)

        test_btn = QPushButton("📤  Send Test Email to Admin")
        test_btn.setMaximumWidth(240)
        test_btn.setStyleSheet(
            "QPushButton{padding:6px 12px;border:1px solid #94a3b8;border-radius:4px;}"
            "QPushButton:hover{background:#e0f2fe;}"
        )
        test_btn.clicked.connect(self._test_email)
        ef.addRow("", test_btn)
        ec_layout.addWidget(eg)
        ec_layout.addStretch()

        # ── Sub-tab: Email Templates ──────────────────────────────────────────
        et = QWidget()
        inner_tabs.addTab(et, "📝  Email Templates")
        et_layout = QVBoxLayout(et)
        et_layout.setSpacing(8)

        info_lbl = QLabel(
            "✏️  Edit the subject line and body for each email lifecycle event below. "
            "Use the {variable} buttons to insert dynamic values. Click Save Template when done."
        )
        info_lbl.setWordWrap(True)
        info_lbl.setStyleSheet(
            "background:#eff6ff; border:1px solid #bfdbfe; border-radius:4px; "
            "padding:8px; color:#1e40af; font-size:11px;"
        )
        et_layout.addWidget(info_lbl)

        sel_row = QHBoxLayout()
        sel_row.addWidget(QLabel("<b>Template event:</b>"))
        self.tmpl_select = QComboBox()
        self.tmpl_select.setMinimumWidth(340)
        self.tmpl_select.addItems([
            "respondent_registered  —  Ticket Registered (to submitter)",
            "admin_alert            —  New Ticket Alert (to admin)",
            "initiated              —  Work Initiated (status → In Progress)",
            "resolved               —  Request Resolved (status → Resolved)",
            "closed                 —  Ticket Closed (status → Closed)",
            "info_needed            —  Information Needed (manual email)",
        ])
        self.tmpl_select.currentIndexChanged.connect(self._load_template_editor)
        sel_row.addWidget(self.tmpl_select)

        reset_tmpl = QPushButton("↩  Reset to Default")
        reset_tmpl.setMaximumWidth(150)
        reset_tmpl.setStyleSheet(
            "QPushButton{padding:5px 10px;border:1px solid #f59e0b;border-radius:3px;color:#92400e;}"
            "QPushButton:hover{background:#fef3c7;}"
        )
        reset_tmpl.clicked.connect(self._reset_template)
        sel_row.addWidget(reset_tmpl)
        sel_row.addStretch()
        et_layout.addLayout(sel_row)

        et_layout.addWidget(QLabel("<b>Subject line:</b>"))
        self.tmpl_subject = QLineEdit()
        self.tmpl_subject.setPlaceholderText("Email subject — use {ticket_id}, {full_name}, etc.")
        et_layout.addWidget(self.tmpl_subject)

        et_layout.addWidget(QLabel("<b>Body:</b>"))
        self.tmpl_body = QTextEdit()
        self.tmpl_body.setMinimumHeight(220)
        self.tmpl_body.setPlaceholderText("Email body — use {variable} placeholders as needed.")
        et_layout.addWidget(self.tmpl_body)

        # Variable insertion buttons
        var_box = QGroupBox("📌  Available {variables} — click to insert at cursor in body")
        var_box.setStyleSheet(
            "QGroupBox{font-size:11px;color:#475569;border:1px solid #e2e8f0;border-radius:5px;}"
        )
        var_hl  = QHBoxLayout(var_box)
        var_hl.setSpacing(4)
        for var in TEMPLATE_VARS_HELP.split():
            v_btn = QPushButton(var)
            v_btn.setStyleSheet(
                "QPushButton{font-size:10px;padding:3px 5px;"
                "border:1px solid #cbd5e1;border-radius:3px;background:#f8fafc;}"
                "QPushButton:hover{background:#e0f2fe;border-color:#0284c7;}"
            )
            v_btn.clicked.connect(lambda _, v=var: self.tmpl_body.insertPlainText(v))
            var_hl.addWidget(v_btn)
        var_hl.addStretch()
        et_layout.addWidget(var_box)

        save_tmpl = QPushButton("💾  Save This Template")
        save_tmpl.setStyleSheet(
            "QPushButton{background:#16a34a;color:white;font-weight:bold;"
            "padding:10px 20px;font-size:13px;border-radius:5px;}"
            "QPushButton:hover{background:#15803d;}"
        )
        save_tmpl.clicked.connect(self._save_template)
        et_layout.addWidget(save_tmpl)
        et_layout.addStretch()

        # ── Sub-tab: Data Source ──────────────────────────────────────────────
        ds = QWidget()
        inner_tabs.addTab(ds, "🔗  Data Source")
        ds_layout = QVBoxLayout(ds)
        ds_layout.setSpacing(10)
        dg = QGroupBox("Google Form CSV & Polling")
        dg.setStyleSheet("QGroupBox{font-weight:bold;}")
        df_form = QFormLayout(dg)
        df_form.setSpacing(8)
        self.s_csv_url       = QLineEdit()
        self.s_csv_url.setMinimumWidth(580)
        self.s_prefix        = QLineEdit()
        self.s_prefix.setMaximumWidth(100)
        self.s_poll_interval = QSpinBox()
        self.s_poll_interval.setRange(5, 3600)
        self.s_poll_interval.setSuffix("  seconds")
        self.s_poll_interval.setMaximumWidth(160)
        df_form.addRow("Google Sheet CSV URL:", self.s_csv_url)
        df_form.addRow("Ticket ID Prefix:",     self.s_prefix)
        df_form.addRow("Poll Interval:",         self.s_poll_interval)
        ds_layout.addWidget(dg)
        ds_layout.addStretch()

        # ── Sub-tab: SLA ──────────────────────────────────────────────────────
        sl = QWidget()
        inner_tabs.addTab(sl, "⏱  SLA Thresholds")
        sl_layout = QVBoxLayout(sl)
        sl_layout.setSpacing(10)
        sg = QGroupBox("Resolution Deadlines (hours after submission)")
        sg.setStyleSheet("QGroupBox{font-weight:bold;}")
        sf = QFormLayout(sg)
        sf.setSpacing(8)
        self.sla_urgent = QSpinBox(); self.sla_urgent.setRange(1, 8760); self.sla_urgent.setSuffix(" h")
        self.sla_high   = QSpinBox(); self.sla_high.setRange(1, 8760);   self.sla_high.setSuffix(" h")
        self.sla_medium = QSpinBox(); self.sla_medium.setRange(1, 8760); self.sla_medium.setSuffix(" h")
        self.sla_low    = QSpinBox(); self.sla_low.setRange(1, 8760);    self.sla_low.setSuffix(" h")
        for w in (self.sla_urgent, self.sla_high, self.sla_medium, self.sla_low):
            w.setMaximumWidth(120)
        sf.addRow("Urgent:", self.sla_urgent)
        sf.addRow("High:",   self.sla_high)
        sf.addRow("Medium:", self.sla_medium)
        sf.addRow("Low:",    self.sla_low)
        sl_layout.addWidget(sg)
        sl_layout.addStretch()

        # ── Sub-tab: Danger Zone ──────────────────────────────────────────────
        dz = QWidget()
        inner_tabs.addTab(dz, "⚠️  Danger Zone")
        dz_layout = QVBoxLayout(dz)
        dz_layout.setSpacing(12)

        loc_box = QGroupBox("📂  Data Location")
        loc_vl = QVBoxLayout(loc_box)
        loc_label = QLabel(
            f"Database:  {DB_NAME}\nSettings:  {SETTINGS_FILE}\n\n"
            "This is where all tickets and app settings are stored on this "
            "computer. Back this folder up periodically."
        )
        loc_label.setWordWrap(True)
        loc_label.setStyleSheet("font-size:11px; color:#475569;")
        loc_vl.addWidget(loc_label)
        open_folder_btn = QPushButton("📂  Open Data Folder")
        open_folder_btn.clicked.connect(self._open_data_folder)
        loc_vl.addWidget(open_folder_btn)
        dz_layout.addWidget(loc_box)

        dz_box = QGroupBox("🛑  Destructive Operations — Irreversible!")
        dz_box.setStyleSheet(
            "QGroupBox{border:2px solid #dc2626;border-radius:6px;"
            "color:#dc2626;font-weight:bold;font-size:13px;padding:8px;}"
        )
        dz_vl = QVBoxLayout(dz_box)
        dz_vl.setSpacing(12)

        warn = QLabel(
            "⚠️  The following actions permanently delete data from the database.\n"
            "There is NO undo. Export a backup before proceeding."
        )
        warn.setStyleSheet(
            "color:#b91c1c; font-size:12px; padding:10px; "
            "background:#fef2f2; border-radius:4px; border:1px solid #fca5a5;"
        )
        warn.setWordWrap(True)
        dz_vl.addWidget(warn)

        kill_btn = QPushButton("🗑️  TRUNCATE ALL RECORDS  (Tickets · Audit Log · Conversations)")
        kill_btn.setStyleSheet(
            "QPushButton{background:#dc2626;color:white;font-weight:bold;"
            "font-size:13px;padding:14px;border-radius:5px;}"
            "QPushButton:hover{background:#b91c1c;}"
        )
        kill_btn.clicked.connect(self._kill_switch)
        dz_vl.addWidget(kill_btn)

        reset_idx_btn = QPushButton("🔄  Reset Form Row Pointer  (re-ingest all rows from row 0 on next poll)")
        reset_idx_btn.setStyleSheet(
            "QPushButton{background:#d97706;color:white;font-weight:bold;"
            "padding:10px;border-radius:5px;}"
            "QPushButton:hover{background:#b45309;}"
        )
        reset_idx_btn.clicked.connect(self._reset_form_index)
        dz_vl.addWidget(reset_idx_btn)

        dz_layout.addWidget(dz_box)
        dz_layout.addStretch()

        # ── Global Save ───────────────────────────────────────────────────────
        save_all = QPushButton("💾  Save All Settings")
        save_all.setStyleSheet(
            "QPushButton{background:#16a34a;color:white;font-weight:bold;"
            "padding:13px;font-size:14px;border-radius:5px;}"
            "QPushButton:hover{background:#15803d;}"
        )
        save_all.clicked.connect(self._save_settings)
        outer.addWidget(save_all)
        outer.addWidget(QLabel(
            "ℹ️  Click Save All Settings to persist Email Config, Data Source, and SLA changes. "
            "Template changes are saved individually with the 'Save This Template' button.",
            styleSheet="color:#64748b; font-size:11px; padding:4px;"
        ))

        self._load_settings_ui()
        self._load_template_editor(0)

    # ─────────────────────────────────────────────────────────────────────────
    # TAB 5 — DAEMON LOG
    # ─────────────────────────────────────────────────────────────────────────
    def _build_daemon_tab(self):
        tab = QWidget()
        self.tabs.addTab(tab, "🖥️  Daemon Log")
        layout = QVBoxLayout(tab)

        hl = QHBoxLayout()
        hl.addWidget(QLabel("<b>Background Fetcher Activity Log</b>"))
        clear_btn = QPushButton("Clear Log")
        clear_btn.setStyleSheet(
            "QPushButton{padding:4px 12px;border:1px solid #94a3b8;border-radius:3px;}"
            "QPushButton:hover{background:#fee2e2;}"
        )
        clear_btn.clicked.connect(lambda: self.daemon_log.clear())
        hl.addWidget(clear_btn)
        hl.addStretch()
        layout.addLayout(hl)

        self.daemon_log = QPlainTextEdit()
        self.daemon_log.setReadOnly(True)
        self.daemon_log.setFont(QFont("Courier New", 9))
        self.daemon_log.setStyleSheet(
            "QPlainTextEdit{background:#0f172a;color:#94a3b8;"
            "border-radius:6px;padding:10px;}"
        )
        layout.addWidget(self.daemon_log)

    def _daemon_log(self, msg: str):
        self.daemon_log.appendPlainText(msg)

    # ─────────────────────────────────────────────────────────────────────────
    # DATA REFRESH
    # ─────────────────────────────────────────────────────────────────────────
    def refresh_all(self):
        self.df = fetch_tickets_dataframe()

        def cnt(col, val):
            return len(self.df[self.df[col] == val]) if not self.df.empty else 0

        def sla_cnt():
            if self.df.empty or "sla_breach" not in self.df.columns:
                return 0
            return len(self.df[self.df["sla_breach"] == 1])

        self._set_kpi(self.card_total, len(self.df))
        self._set_kpi(self.card_open,  cnt("status", "Open"))
        self._set_kpi(self.card_prog,  cnt("status", "In Progress"))
        self._set_kpi(self.card_res,   cnt("status", "Resolved"))
        self._set_kpi(self.card_sla,   sla_cnt())

        curr_cat = self.cat_filter.currentText()
        self.cat_filter.blockSignals(True)
        self.cat_filter.clear()
        self.cat_filter.addItem("All Categories")
        if not self.df.empty and "category" in self.df.columns:
            for c in sorted(self.df["category"].dropna().unique()):
                self.cat_filter.addItem(str(c))
        self.cat_filter.setCurrentText(curr_cat if curr_cat else "All Categories")
        self.cat_filter.blockSignals(False)

        self.em_ticket_combo.blockSignals(True)
        self.em_ticket_combo.clear()
        if not self.df.empty:
            for _, r in self.df.iterrows():
                self.em_ticket_combo.addItem(
                    f"{r['ticket_id']} — {r['full_name']} ({str(r.get('subject',''))[:40]})"
                )
        self.em_ticket_combo.blockSignals(False)

        self._apply_filters()
        self._render_charts()

    # ─────────────────────────────────────────────────────────────────────────
    # TABLE FILTER
    # ─────────────────────────────────────────────────────────────────────────
    def _apply_filters(self):
        if self.df.empty:
            self.table.setRowCount(0)
            return

        fd = self.df.copy()
        st = self.status_filter.currentText()
        if st != "All Statuses":
            fd = fd[fd["status"] == st]
        cat = self.cat_filter.currentText()
        if cat != "All Categories":
            fd = fd[fd["category"] == cat]
        prio = self.prio_filter.currentText()
        if prio != "All Priorities":
            fd = fd[fd["priority"] == prio]
        srch = self.search_input.text().lower().strip()
        if srch:
            fd = fd[fd.astype(str).apply(
                lambda r: r.str.lower().str.contains(srch).any(), axis=1
            )]

        COLS = [
            "ticket_id", "timestamp", "priority", "status", "full_name",
            "department", "block", "specific_location", "room_type", "category",
            "sub_category", "description", "assigned_to", "sla_breach",
        ]
        COLS = [c for c in COLS if c in fd.columns]

        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(fd))
        self.table.setColumnCount(len(COLS))
        self.table.setHorizontalHeaderLabels(
            [c.replace("_", " ").title() for c in COLS]
        )

        STATUS_BG = {
            "Open":              "#fef3c7",
            "In Progress":       "#e0f2fe",
            "Resolved":          "#dcfce7",
            "Closed":            "#f1f5f9",
            "Awaiting Response": "#fde8ff",
        }

        for i, (_, row) in enumerate(fd[COLS].iterrows()):
            for j, col in enumerate(COLS):
                val     = row[col]
                display = "⚠️ YES" if col == "sla_breach" and str(val) == "1" else (
                    str(val) if pd.notna(val) else ""
                )
                item = QTableWidgetItem(display)
                item.setTextAlignment(Qt.AlignVCenter | Qt.AlignLeft)

                if col == "status":
                    bg = STATUS_BG.get(str(val), "")
                    if bg:
                        item.setBackground(QColor(bg))
                if col == "priority":
                    colours = {"Urgent": "#dc2626", "High": "#ea580c"}
                    c_col = colours.get(str(val))
                    if c_col:
                        item.setForeground(QColor(c_col))
                        item.setFont(QFont("Arial", 9, QFont.Bold))
                if col == "sla_breach" and str(val) == "1":
                    item.setForeground(QColor("#dc2626"))
                    item.setFont(QFont("Arial", 9, QFont.Bold))

                self.table.setItem(i, j, item)

        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setStretchLastSection(True)

    # ─────────────────────────────────────────────────────────────────────────
    # ANALYTICS CHARTS   (all figsize on Figure(), never on subplots())
    # ─────────────────────────────────────────────────────────────────────────
    def _render_charts(self):
        an_from_dt = pd.Timestamp(self.an_from.date().toPyDate())
        an_to_dt   = pd.Timestamp(self.an_to.date().toPyDate()) + pd.Timedelta(days=1)
        gran_map   = {"Day": "D", "Week": "W", "Month": "ME"}
        gran_key   = gran_map.get(self.gran_combo.currentText(), "W")

        def no_data(fig, canvas, msg="No data in selected range."):
            fig.clear()
            ax = fig.add_subplot(111)
            ax.text(0.5, 0.5, msg, ha="center", va="center", fontsize=13, color="#94a3b8")
            ax.set_axis_off()
            canvas.draw()

        if self.df.empty:
            for fig, canvas in [
                (self.fig_ov,   self.canvas_ov),
                (self.fig_cat,  self.canvas_cat),
                (self.fig_tr,   self.canvas_tr),
                (self.fig_sla,  self.canvas_sla),
                (self.fig_heat, self.canvas_heat),
            ]:
                no_data(fig, canvas, "No ticket data yet.")
            return

        df = self.df.copy()
        if "timestamp" in df.columns:
            df["_ts"] = parse_datetime(df["timestamp"])
            df_filt   = df[(df["_ts"] >= an_from_dt) & (df["_ts"] < an_to_dt)].copy()
        else:
            df_filt = df.copy()

        if df_filt.empty:
            for fig, canvas in [
                (self.fig_ov,   self.canvas_ov),
                (self.fig_cat,  self.canvas_cat),
                (self.fig_tr,   self.canvas_tr),
                (self.fig_sla,  self.canvas_sla),
                (self.fig_heat, self.canvas_heat),
            ]:
                no_data(fig, canvas)
            return

        # ── Overview ──────────────────────────────────────────────────────────
        self.fig_ov.clear()
        ax1, ax2, ax3 = self.fig_ov.subplots(1, 3)

        status_vc = df_filt["status"].value_counts()
        st_colors = ["#d97706", "#0284c7", "#16a34a", "#64748b", "#dc2626", "#7c3aed"]
        wedges, texts, autotexts = ax1.pie(
            status_vc, labels=status_vc.index, autopct="%1.0f%%",
            colors=st_colors[:len(status_vc)], startangle=140, pctdistance=0.82,
        )
        for at in autotexts:
            at.set_fontsize(8)
        ax1.set_title("Status Distribution", fontweight="bold", pad=10)

        prio_order = [p for p in ["Urgent", "High", "Medium", "Low"]
                      if p in df_filt["priority"].values]
        prio_vc    = df_filt["priority"].value_counts().reindex(prio_order).fillna(0)
        p_colors   = ["#dc2626", "#ea580c", "#0284c7", "#16a34a"][:len(prio_vc)]
        bars = ax2.bar(prio_vc.index, prio_vc.values, color=p_colors, edgecolor="white", width=0.6)
        for b in bars:
            ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.2,
                     int(b.get_height()), ha="center", fontsize=9, fontweight="bold")
        ax2.set_title("Priority Breakdown", fontweight="bold")
        ax2.set_ylabel("Tickets")
        ax2.spines["top"].set_visible(False)
        ax2.spines["right"].set_visible(False)

        dept_vc  = df_filt["department"].value_counts().head(10)
        bars_h = ax3.barh(dept_vc.index[::-1], dept_vc.values[::-1], color=PALETTE[:len(dept_vc)])
        ax3.set_title("Top 10 Departments", fontweight="bold")
        ax3.set_xlabel("Tickets")
        ax3.spines["top"].set_visible(False)
        ax3.spines["right"].set_visible(False)
        for b in bars_h:
            ax3.text(b.get_width() + 0.1, b.get_y() + b.get_height() / 2,
                     int(b.get_width()), va="center", fontsize=8)

        self.fig_ov.tight_layout(pad=2.0)
        self.canvas_ov.draw()

        # ── Category Breakdown ────────────────────────────────────────────────
        self.fig_cat.clear()
        ax_c1, ax_c2 = self.fig_cat.subplots(1, 2)

        cat_vc = df_filt["category"].value_counts()
        ax_c1.barh(cat_vc.index[::-1], cat_vc.values[::-1],
                   color=PALETTE[:len(cat_vc)], edgecolor="white")
        ax_c1.set_title("Issues by Category", fontweight="bold")
        ax_c1.set_xlabel("Tickets")
        ax_c1.spines["top"].set_visible(False)
        ax_c1.spines["right"].set_visible(False)
        for i, v in enumerate(cat_vc.values[::-1]):
            ax_c1.text(v + 0.1, i, str(v), va="center", fontsize=9)

        sub_vc = df_filt["sub_category"].replace("", pd.NA).dropna().value_counts().head(12)
        ax_c2.barh(sub_vc.index[::-1], sub_vc.values[::-1], color="#0891b2", edgecolor="white")
        ax_c2.set_title("Top 12 Sub-Categories", fontweight="bold")
        ax_c2.set_xlabel("Tickets")
        ax_c2.spines["top"].set_visible(False)
        ax_c2.spines["right"].set_visible(False)
        for i, v in enumerate(sub_vc.values[::-1]):
            ax_c2.text(v + 0.1, i, str(v), va="center", fontsize=8)

        self.fig_cat.tight_layout(pad=2.0)
        self.canvas_cat.draw()

        # ── Timeline ──────────────────────────────────────────────────────────
        self.fig_tr.clear()
        ax_t1, ax_t2 = self.fig_tr.subplots(1, 2)

        metric   = self.metric_combo.currentText()
        df_valid = df_filt.dropna(subset=["_ts"]).copy()

        if not df_valid.empty:
            df_ts = df_valid.set_index("_ts").sort_index()

            if metric == "Tickets Logged":
                series = df_ts.resample(gran_key).size()
            elif metric == "Open":
                series = df_ts[df_ts["status"] == "Open"].resample(gran_key).size()
            elif metric == "Resolved":
                series = df_ts[df_ts["status"] == "Resolved"].resample(gran_key).size()
            elif metric == "SLA Breaches":
                if "sla_breach" in df_ts.columns:
                    series = df_ts[df_ts["sla_breach"] == 1].resample(gran_key).size()
                else:
                    series = pd.Series(dtype=int)
            else:
                series = df_ts.resample(gran_key).size()

            if not series.empty:
                ax_t1.plot(series.index, series.values, marker="o", color="#4f46e5", linewidth=2)
                ax_t1.fill_between(series.index, series.values, alpha=0.12, color="#4f46e5")
                gran_label = self.gran_combo.currentText()
                ax_t1.set_title(f"{metric} — per {gran_label}", fontweight="bold")
                ax_t1.set_ylabel("Count")
                ax_t1.tick_params(axis="x", rotation=35)
                ax_t1.spines["top"].set_visible(False)
                ax_t1.spines["right"].set_visible(False)

                cum = series.cumsum()
                ax_t2.plot(cum.index, cum.values, marker=".", color="#dc2626", linewidth=2)
                ax_t2.fill_between(cum.index, cum.values, alpha=0.10, color="#dc2626")
                ax_t2.set_title(f"Cumulative {metric}", fontweight="bold")
                ax_t2.set_ylabel("Cumulative Count")
                ax_t2.tick_params(axis="x", rotation=35)
                ax_t2.spines["top"].set_visible(False)
                ax_t2.spines["right"].set_visible(False)
            else:
                ax_t1.text(0.5, 0.5, "No data for selected metric/range",
                           ha="center", va="center", color="#94a3b8")
                ax_t2.text(0.5, 0.5, "No data for selected metric/range",
                           ha="center", va="center", color="#94a3b8")
        else:
            ax_t1.text(0.5, 0.5, "No timestamp data available", ha="center", va="center", color="#94a3b8")
            ax_t2.text(0.5, 0.5, "No timestamp data available", ha="center", va="center", color="#94a3b8")

        self.fig_tr.tight_layout(pad=2.0)
        self.canvas_tr.draw()

        # ── SLA & Resolution ──────────────────────────────────────────────────
        self.fig_sla.clear()
        ax_s1, ax_s2 = self.fig_sla.subplots(1, 2)

        if "sla_breach" in df_filt.columns:
            breach_by_cat = (
                df_filt.groupby("category")["sla_breach"]
                .sum()
                .sort_values(ascending=False)
            )
            breach_by_cat = breach_by_cat[breach_by_cat > 0]
            if not breach_by_cat.empty:
                bars_sla = ax_s1.bar(
                    breach_by_cat.index, breach_by_cat.values,
                    color="#dc2626", edgecolor="white",
                )
                for b in bars_sla:
                    ax_s1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.05,
                               int(b.get_height()), ha="center", fontsize=9)
                ax_s1.set_title("SLA Breaches by Category", fontweight="bold")
                ax_s1.set_ylabel("Breach Count")
                ax_s1.tick_params(axis="x", rotation=30)
                ax_s1.spines["top"].set_visible(False)
                ax_s1.spines["right"].set_visible(False)
            else:
                ax_s1.text(0.5, 0.5, "✅  No SLA breaches in selected range",
                           ha="center", va="center", fontsize=12, color="#16a34a")
                ax_s1.set_axis_off()
        ax_s1.set_title("SLA Breaches by Category", fontweight="bold")

        if "resolution_date" in df_filt.columns and "_ts" in df_filt.columns:
            df_res = df_filt[
                df_filt["resolution_date"].notna() & (df_filt["resolution_date"] != "")
            ].copy()
            if not df_res.empty:
                df_res["_res"] = parse_datetime(df_res["resolution_date"])
                df_res["hrs"] = (
                    df_res["_res"] - df_res["_ts"]
                ).dt.total_seconds() / 3600
                df_res = df_res[df_res["hrs"] > 0]
                if not df_res.empty:
                    ax_s2.hist(
                        df_res["hrs"].clip(upper=300), bins=15,
                        color="#7c3aed", edgecolor="white",
                    )
                    ax_s2.set_title("Resolution Time Distribution", fontweight="bold")
                    ax_s2.set_xlabel("Hours to Resolve")
                    ax_s2.set_ylabel("Tickets")
                    ax_s2.spines["top"].set_visible(False)
                    ax_s2.spines["right"].set_visible(False)
                    median_h = df_res["hrs"].median()
                    ax_s2.axvline(median_h, color="#dc2626", linestyle="--",
                                  label=f"Median: {median_h:.0f}h")
                    ax_s2.legend(fontsize=9)
                else:
                    ax_s2.text(0.5, 0.5, "No resolved tickets in range",
                               ha="center", va="center", color="#94a3b8")
            else:
                ax_s2.text(0.5, 0.5, "No resolved tickets yet",
                           ha="center", va="center", color="#94a3b8")
        ax_s2.set_title("Resolution Time Distribution", fontweight="bold")

        self.fig_sla.tight_layout(pad=2.0)
        self.canvas_sla.draw()

        # Audit log table
        conn = get_db()
        audit_df = pd.read_sql_query(
            "SELECT timestamp,ticket_id,old_status,new_status,admin_note "
            "FROM audit_log ORDER BY id DESC LIMIT 80",
            conn,
        )
        conn.close()
        self._fill_table(self.audit_table, audit_df)

        # ── Submission Heatmap  (FIXED: no figsize in subplots()) ─────────────
        self.fig_heat.clear()
        ax_h1, ax_h2 = self.fig_heat.subplots(1, 2)   # ← figsize already set on Figure()

        if "timestamp" in df_filt.columns and not df_filt.empty:
            df_hm = df_filt.dropna(subset=["_ts"]).copy()
            if not df_hm.empty:
                df_hm["_dow"]  = df_hm["_ts"].dt.dayofweek
                df_hm["_hour"] = df_hm["_ts"].dt.hour

                heat_data = (
                    df_hm.groupby(["_dow", "_hour"])
                    .size()
                    .unstack(fill_value=0)
                    .reindex(index=range(7), columns=range(24), fill_value=0)
                )
                im1 = ax_h1.imshow(
                    heat_data.values, aspect="auto", cmap="YlOrRd", interpolation="nearest"
                )
                self.fig_heat.colorbar(im1, ax=ax_h1, shrink=0.75, label="Submissions")
                ax_h1.set_yticks(range(7))
                ax_h1.set_yticklabels(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
                ax_h1.set_xticks(range(0, 24, 2))
                ax_h1.set_xticklabels(
                    [f"{h:02d}:00" for h in range(0, 24, 2)], rotation=45, fontsize=8
                )
                ax_h1.set_title("Submissions: Day of Week × Hour of Day", fontweight="bold")
                ax_h1.set_xlabel("Hour of Day")
                ax_h1.set_ylabel("Day of Week")

                if "block" in df_hm.columns and "priority" in df_hm.columns:
                    heat2 = (
                        df_hm.groupby(["block", "priority"])
                        .size()
                        .unstack(fill_value=0)
                        .reindex(columns=["Urgent", "High", "Medium", "Low"], fill_value=0)
                    )
                    heat2 = heat2.head(15)
                    im2 = ax_h2.imshow(
                        heat2.values, aspect="auto", cmap="Blues", interpolation="nearest"
                    )
                    self.fig_heat.colorbar(im2, ax=ax_h2, shrink=0.75, label="Tickets")
                    ax_h2.set_xticks(range(len(heat2.columns)))
                    ax_h2.set_xticklabels(heat2.columns)
                    ax_h2.set_yticks(range(len(heat2.index)))
                    ax_h2.set_yticklabels(heat2.index, fontsize=8)
                    ax_h2.set_title("Block × Priority Distribution", fontweight="bold")
                    ax_h2.set_xlabel("Priority")
                    ax_h2.set_ylabel("Block")
                else:
                    ax_h2.text(0.5, 0.5, "No block / priority data", ha="center", va="center",
                               color="#94a3b8")
                    ax_h2.set_axis_off()
            else:
                ax_h1.text(0.5, 0.5, "No data with timestamps", ha="center", va="center",
                           color="#94a3b8")
                ax_h1.set_axis_off()
                ax_h2.set_axis_off()
        else:
            ax_h1.text(0.5, 0.5, "No timestamp data available", ha="center", va="center",
                       color="#94a3b8")
            ax_h1.set_axis_off()
            ax_h2.set_axis_off()

        self.fig_heat.tight_layout(pad=2.0)
        self.canvas_heat.draw()

    def _fill_table(self, tbl: QTableWidget, df: pd.DataFrame):
        tbl.setRowCount(len(df))
        tbl.setColumnCount(len(df.columns))
        tbl.setHorizontalHeaderLabels(
            [c.replace("_", " ").title() for c in df.columns]
        )
        for i, (_, row) in enumerate(df.iterrows()):
            for j, col in enumerate(df.columns):
                val = row[col]
                tbl.setItem(i, j, QTableWidgetItem(
                    str(val if pd.notna(val) else "")
                ))
        tbl.resizeColumnsToContents()

    # ─────────────────────────────────────────────────────────────────────────
    # EMAIL DISPATCHER
    # ─────────────────────────────────────────────────────────────────────────
    def _populate_email_template(self):
        txt = self.em_ticket_combo.currentText()
        if not txt or self.df.empty:
            return
        tid = txt.split(" — ")[0]
        mf  = self.df[self.df["ticket_id"] == tid]
        if mf.empty:
            return
        r   = mf.iloc[0].to_dict()
        self.em_to.setText(
            str(r.get("verified_email") or r.get("submitter_email") or "")
        )

        t    = self.em_template.currentText()
        cfg  = load_settings()
        tmpl = cfg.get("templates", DEFAULT_TEMPLATES)

        tkey_map = {
            "Initiated / Work In Progress":       "initiated",
            "Resolved & Closed":                  "resolved",
            "Ticket Closed":                      "closed",
            "Information Needed from Submitter":  "info_needed",
        }
        tkey = tkey_map.get(t, "")
        if tkey:
            self.em_subject.setText(
                render_template(tmpl.get(f"{tkey}_subject", ""), r)
            )
            self.em_body.setText(
                render_template(tmpl.get(f"{tkey}_body", ""), r)
            )

    def _dispatch_email(self):
        to   = self.em_to.text().strip()
        subj = self.em_subject.text().strip()
        body = self.em_body.toPlainText().strip()
        if not to or not subj or not body:
            QMessageBox.warning(self, "Missing Fields", "Fill in Recipient, Subject, and Body.")
            return
        ok, msg = send_smtp_email(to, subj, body)
        if ok:
            QMessageBox.information(self, "✅ Sent", f"Email dispatched to {to}.")
        else:
            QMessageBox.critical(self, "❌ Failed", f"Could not send:\n{msg}")

    # ─────────────────────────────────────────────────────────────────────────
    # SETTINGS LOAD / SAVE
    # ─────────────────────────────────────────────────────────────────────────
    def _load_settings_ui(self):
        s = load_settings()
        self.s_sender_email.setText(s.get("sender_email", ""))
        self.s_sender_password.setText(s.get("sender_password", ""))
        self.s_admin_email.setText(s.get("admin_email", ""))
        self.s_csv_url.setText(s.get("csv_url", ""))
        self.s_prefix.setText(s.get("school_prefix", "SCHOOL"))
        self.s_poll_interval.setValue(s.get("poll_interval", 10))
        sla = s.get("sla", DEFAULT_SETTINGS["sla"])
        self.sla_urgent.setValue(sla.get("Urgent", 5))
        self.sla_high.setValue(sla.get("High", 24))
        self.sla_medium.setValue(sla.get("Medium", 72))
        self.sla_low.setValue(sla.get("Low", 168))

    def _save_settings(self):
        s = load_settings()
        s["sender_email"]    = self.s_sender_email.text().strip()
        s["sender_password"] = self.s_sender_password.text().strip()
        s["admin_email"]     = self.s_admin_email.text().strip()
        s["csv_url"]         = self.s_csv_url.text().strip()
        s["school_prefix"]   = self.s_prefix.text().strip() or "SCHOOL"
        s["poll_interval"]   = self.s_poll_interval.value()
        s["sla"] = {
            "Urgent": self.sla_urgent.value(),
            "High":   self.sla_high.value(),
            "Medium": self.sla_medium.value(),
            "Low":    self.sla_low.value(),
        }
        save_settings(s)
        QMessageBox.information(
            self, "✅ Settings Saved",
            f"Settings saved to:\n{SETTINGS_FILE}\n\n"
            "The background daemon will apply them on its next poll cycle."
        )

    def _test_email(self):
        cfg = {
            "sender_email":    self.s_sender_email.text().strip(),
            "sender_password": self.s_sender_password.text().strip(),
            "admin_email":     self.s_admin_email.text().strip(),
        }
        admin = cfg["admin_email"]
        if not admin:
            QMessageBox.warning(self, "Missing", "Enter an Admin Email first.")
            return
        prefix = self.s_prefix.text().strip() or "SCHOOL"
        ok, msg = send_smtp_email(
            admin,
            f"{prefix} Maintenance — SMTP Test",
            "If you received this, your Gmail SMTP configuration is working correctly.\n\n"
            f"— {prefix} Facility Command Centre",
            cfg,
        )
        if ok:
            QMessageBox.information(self, "✅ Success", f"Test email delivered to {admin}.")
        else:
            QMessageBox.critical(self, "❌ Failed", f"Could not send:\n{msg}")

    # ── Template Editor ───────────────────────────────────────────────────────
    _TMPL_KEYS = [
        "respondent_registered",
        "admin_alert",
        "initiated",
        "resolved",
        "closed",
        "info_needed",
    ]

    def _load_template_editor(self, index: int):
        if index < 0 or index >= len(self._TMPL_KEYS):
            return
        key  = self._TMPL_KEYS[index]
        s    = load_settings()
        tmpl = s.get("templates", DEFAULT_TEMPLATES)
        self.tmpl_subject.setText(tmpl.get(f"{key}_subject", ""))
        self.tmpl_body.setPlainText(tmpl.get(f"{key}_body", ""))

    def _save_template(self):
        index = self.tmpl_select.currentIndex()
        if index < 0 or index >= len(self._TMPL_KEYS):
            return
        key  = self._TMPL_KEYS[index]
        s    = load_settings()
        tmpl = s.setdefault("templates", {})
        tmpl[f"{key}_subject"] = self.tmpl_subject.text().strip()
        tmpl[f"{key}_body"]    = self.tmpl_body.toPlainText()
        save_settings(s)
        QMessageBox.information(
            self, "✅ Template Saved",
            f"Template '{key}' saved.\n"
            "It will be used from the next notification onwards."
        )

    def _reset_template(self):
        index = self.tmpl_select.currentIndex()
        if index < 0 or index >= len(self._TMPL_KEYS):
            return
        key = self._TMPL_KEYS[index]
        self.tmpl_subject.setText(DEFAULT_TEMPLATES.get(f"{key}_subject", ""))
        self.tmpl_body.setPlainText(DEFAULT_TEMPLATES.get(f"{key}_body", ""))
        QMessageBox.information(
            self, "Reset to Default",
            "Template reset to factory defaults.\n"
            "Click 'Save This Template' to persist the change."
        )

    # ── Danger Zone ───────────────────────────────────────────────────────────
    def _open_data_folder(self):
        folder = os.path.dirname(DB_NAME)
        try:
            if sys.platform == "darwin":
                subprocess.run(["open", folder], check=False)
            elif sys.platform == "win32":
                os.startfile(folder)
            else:
                subprocess.run(["xdg-open", folder], check=False)
        except Exception as e:
            QMessageBox.information(
                self, "Data Folder",
                f"Could not open the folder automatically.\n\nLocation:\n{folder}\n\nError: {e}"
            )

    def _kill_switch(self):
        reply = QMessageBox.warning(
            self,
            "⚠️  CONFIRM TRUNCATION",
            "This will permanently DELETE all tickets, audit logs, and conversations "
            "from the database.\n\n"
            "This action CANNOT be undone. Have you exported a backup?\n\n"
            "Click OK to proceed to the final confirmation, or Cancel to abort.",
            QMessageBox.Ok | QMessageBox.Cancel,
            QMessageBox.Cancel,
        )
        if reply != QMessageBox.Ok:
            return

        text, ok = QInputDialog.getText(
            self,
            "Final Confirmation",
            "Type  DELETE  (all caps) to permanently erase all records:",
        )
        if not ok or text.strip() != "DELETE":
            QMessageBox.information(self, "Cancelled", "Truncation cancelled — no data was deleted.")
            return

        truncate_all_records()
        self.refresh_all()
        QMessageBox.information(
            self, "✅ Done",
            "All records have been permanently deleted.\nThe database is now empty."
        )

    def _reset_form_index(self):
        reply = QMessageBox.question(
            self, "Reset Form Row Pointer",
            "This will reset the Google Form row pointer to -1,\n"
            "causing the fetcher to re-ingest ALL rows from the sheet on the next poll.\n\n"
            "Proceed?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            set_last_processed(-1)
            QMessageBox.information(
                self, "✅ Reset",
                "Row pointer reset. All rows will be re-ingested on the next poll cycle."
            )

    # ─────────────────────────────────────────────────────────────────────────
    # TICKET ACTIONS
    # ─────────────────────────────────────────────────────────────────────────
    def _get_ticket_by_row(self, row: int) -> dict | None:
        tid_item = self.table.item(row, 0)
        if not tid_item:
            return None
        tid = tid_item.text()
        mf  = self.df[self.df["ticket_id"] == tid]
        return mf.iloc[0].to_dict() if not mf.empty else None

    def _open_detail_dialog(self, row, col):
        td = self._get_ticket_by_row(row)
        if td:
            TicketDetailDialog(td, self).exec_()

    def _update_selected(self):
        r = self.table.currentRow()
        if r < 0:
            QMessageBox.information(self, "Select a ticket", "Click a row first to select it.")
            return
        td = self._get_ticket_by_row(r)
        if not td:
            return
        dlg = UpdateStatusDialog(td, self)
        if dlg.exec_() == QDialog.Accepted:
            self.refresh_all()

    def _bulk_update(self):
        selected_rows = sorted(set(idx.row() for idx in self.table.selectedIndexes()))
        if len(selected_rows) < 2:
            QMessageBox.information(
                self, "Select Multiple Rows",
                "Hold Ctrl and click to select multiple rows, then click Bulk Update."
            )
            return
        tids = [self.table.item(r, 0).text() for r in selected_rows if self.table.item(r, 0)]
        dlg  = BulkUpdateDialog(tids, self)
        if dlg.exec_() == QDialog.Accepted:
            self.refresh_all()

    def _add_ticket(self):
        dlg = AddTicketDialog(self)
        if dlg.exec_() == QDialog.Accepted:
            self.refresh_all()

    def _jump_to_email(self):
        r = self.table.currentRow()
        if r >= 0:
            tid = self.table.item(r, 0).text() if self.table.item(r, 0) else ""
            for i in range(self.em_ticket_combo.count()):
                if self.em_ticket_combo.itemText(i).startswith(tid):
                    self.em_ticket_combo.setCurrentIndex(i)
                    break
        self.tabs.setCurrentIndex(2)

    def _open_export(self):
        if self.df.empty:
            QMessageBox.warning(self, "No Data", "No ticket records to export.")
            return
        ExportDialog(self.df, self).exec_()


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
def _resource_path(relative_path: str) -> str:
    """
    Resolve a bundled resource (e.g. splash.png) whether running as a plain
    .py script or as a PyInstaller-frozen app. PyInstaller unpacks bundled
    data files to a temp/bundle dir exposed as sys._MEIPASS at runtime; a
    plain script just uses its own folder.
    """
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative_path)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    _apply_light_palette(app)
    app.setStyleSheet(APP_STYLESHEET)

    font = QFont("Segoe UI", 9) if sys.platform == "win32" else QFont("Arial", 10)
    app.setFont(font)

    # Show a splash screen immediately, before the slow parts of startup
    # (DB init, building matplotlib canvases, etc.) even begin. This is a
    # real Qt widget, not a packaging-tool feature, so it works identically
    # whether the app is launched as a raw script, a PyInstaller build, or
    # any other packaging tool, on both macOS and Windows.
    splash = None
    splash_path = _resource_path("splash.png")
    if os.path.exists(splash_path):
        splash_pix = QPixmap(splash_path)
        splash = QSplashScreen(splash_pix, Qt.WindowStaysOnTopHint)
        splash.show()
        app.processEvents()

    init_db()

    w = MainWindow()

    if splash is not None:
        splash.finish(w)

    w.show()
    sys.exit(app.exec_())