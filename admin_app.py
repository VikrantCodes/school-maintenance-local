#!/usr/bin/env python3
# admin_app.py - School Maintenance Dashboard (generic template)

import sys
import os
import sqlite3
import pandas as pd
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import webbrowser

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTabWidget, QTableWidget, QTableWidgetItem, QPushButton, QLineEdit,
    QComboBox, QLabel, QTextEdit, QDialog, QMessageBox, QFileDialog,
    QGroupBox, QGridLayout, QFrame, QCheckBox
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont

import matplotlib
matplotlib.use('Qt5Agg')
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# PLACEHOLDER CONFIG — replace with your own credentials before running.
SENDER_EMAIL = "YOUR_SENDER_EMAIL@example.com"
SENDER_PASSWORD = "YOUR_APP_PASSWORD_HERE"
ADMIN_EMAIL = "YOUR_ADMIN_EMAIL@example.com"
SCHOOL_PREFIX = "SCHOOL"
DB_NAME = "maintenance.db"

def get_db():
    return sqlite3.connect(DB_NAME)

def fetch_tickets_dataframe():
    conn = get_db()
    query = "SELECT * FROM tickets ORDER BY timestamp DESC"
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df

def update_ticket_in_db(ticket_id, new_status, notes, assigned_to, flag_to_update=None):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT status FROM tickets WHERE ticket_id = ?", (ticket_id,))
    res = c.fetchone()
    old_status = res[0] if res else "Unknown"

    now_str = datetime.now().isoformat()
    res_date = now_str if new_status in ['Resolved', 'Closed'] else ''

    c.execute("""
        UPDATE tickets 
        SET status=?, resolution_notes=?, assigned_to=?, last_updated=?, resolution_date=?
        WHERE ticket_id=?
    """, (new_status, notes, assigned_to, now_str, res_date, ticket_id))

    if flag_to_update:
        c.execute(f"UPDATE tickets SET {flag_to_update} = 1 WHERE ticket_id = ?", (ticket_id,))

    c.execute("""
        INSERT INTO audit_log (timestamp, ticket_id, old_status, new_status, admin_note)
        VALUES (?, ?, ?, ?, ?)
    """, (now_str, ticket_id, old_status, new_status, notes))

    conn.commit()
    conn.close()

def send_smtp_email(to_email, subject, body_text):
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        return False, "SMTP email or App Password not configured."
    try:
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = to_email
        msg['Subject'] = subject
        msg.attach(MIMEText(body_text, 'plain'))

        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)
        server.quit()
        return True, "Email sent successfully!"
    except Exception as e:
        return False, str(e)

class UpdateStatusDialog(QDialog):
    def __init__(self, ticket_data, parent=None):
        super().__init__(parent)
        self.ticket_data = ticket_data
        self.setWindowTitle(f"Update Ticket: {ticket_data.get('ticket_id', '')}")
        self.setGeometry(300, 200, 550, 450)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)

        tid = self.ticket_data.get('ticket_id', '')
        fname = self.ticket_data.get('full_name', 'Anonymous')
        dept = self.ticket_data.get('department', '')
        block = self.ticket_data.get('block', '')
        loc = self.ticket_data.get('specific_location', '')
        subcat = self.ticket_data.get('sub_category', '')
        desc_text = self.ticket_data.get('description', '')

        hdr = QLabel(f"<b>Ticket:</b> {tid} | <b>Submitted by:</b> {fname} ({dept})")
        layout.addWidget(hdr)

        desc = QLabel(f"<b>Location:</b> {block} - {loc}<br>"
                      f"<b>Issue:</b> {subcat}<br>"
                      f"<b>Description:</b> {desc_text}")
        desc.setWordWrap(True)
        desc.setStyleSheet("background: #f0f4f8; padding: 10px; border-radius: 5px;")
        layout.addWidget(desc)

        grid = QGridLayout()
        grid.addWidget(QLabel("Set Status:"), 0, 0)
        self.status_combo = QComboBox()
        self.status_combo.addItems(["Open", "In Progress", "Awaiting Response", "Resolved", "Closed"])
        self.status_combo.setCurrentText(str(self.ticket_data.get('status', 'Open')))
        grid.addWidget(self.status_combo, 0, 1)

        grid.addWidget(QLabel("Assigned Technician:"), 1, 0)
        self.assigned_edit = QLineEdit()
        self.assigned_edit.setText(str(self.ticket_data.get('assigned_to') or ""))
        grid.addWidget(self.assigned_edit, 1, 1)

        layout.addLayout(grid)

        layout.addWidget(QLabel("Resolution / Admin Notes:"))
        self.notes_edit = QTextEdit()
        self.notes_edit.setText(str(self.ticket_data.get('resolution_notes') or ""))
        layout.addWidget(self.notes_edit)

        self.send_email_chk = QCheckBox("Automatically send status notification email to respondent")
        self.send_email_chk.setChecked(True)
        layout.addWidget(self.send_email_chk)

        btn_box = QHBoxLayout()
        save_btn = QPushButton("💾 Save Updates")
        save_btn.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold; padding: 8px;")
        save_btn.clicked.connect(self.save_changes)
        btn_box.addWidget(save_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_box.addWidget(cancel_btn)

        layout.addLayout(btn_box)

    def save_changes(self):
        new_status = self.status_combo.currentText()
        notes = self.notes_edit.toPlainText().strip()
        assigned = self.assigned_edit.text().strip()
        ticket_id = self.ticket_data.get('ticket_id', '')
        
        recipient = self.ticket_data.get('verified_email') or self.ticket_data.get('submitter_email', '')

        flag_to_update = None
        if new_status == 'In Progress':
            flag_to_update = 'mail_initiated_sent'
        elif new_status == 'Resolved':
            flag_to_update = 'mail_resolved_sent'
        elif new_status == 'Closed':
            flag_to_update = 'mail_closed_sent'

        if self.send_email_chk.isChecked() and recipient:
            subj = f"[{ticket_id}] Maintenance Request Status Update: {new_status}"
            body = (f"Hello {self.ticket_data.get('full_name', '')},\n\n"
                    f"Your maintenance request ({ticket_id}) status has been updated.\n\n"
                    f"• Status: {new_status}\n"
                    f"• Location: {self.ticket_data.get('block', '')} - {self.ticket_data.get('specific_location', '')}\n"
                    f"• Assigned Technician: {assigned if assigned else 'Facility Team'}\n"
                    f"• Resolution Notes: {notes if notes else 'N/A'}\n\n"
                    f"Thank you,\nFacility Management Team\n{SCHOOL_PREFIX} International School")
            
            ok, msg = send_smtp_email(recipient, subj, body)
            if ok:
                update_ticket_in_db(ticket_id, new_status, notes, assigned, flag_to_update)
                QMessageBox.information(self, "Success", f"Ticket updated and notification email sent to {recipient}.")
            else:
                update_ticket_in_db(ticket_id, new_status, notes, assigned)
                QMessageBox.warning(self, "Saved with Email Warning", f"Status saved in database, but email delivery failed: {msg}")
        else:
            update_ticket_in_db(ticket_id, new_status, notes, assigned)
            QMessageBox.information(self, "Success", "Ticket status successfully updated.")

        self.accept()

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{SCHOOL_PREFIX} International School - Facility Command Center")
        self.setGeometry(80, 80, 1280, 800)
        self.df = pd.DataFrame()

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        self.tab_tickets = QWidget()
        self.setup_tickets_tab()
        self.tabs.addTab(self.tab_tickets, "📋 Ticket Operations")

        self.tab_analytics = QWidget()
        self.setup_analytics_tab()
        self.tabs.addTab(self.tab_analytics, "📊 Real-Time Analytics")

        self.tab_email = QWidget()
        self.setup_email_tab()
        self.tabs.addTab(self.tab_email, "✉️ Email Dispatcher")

        self.refresh_all_data()

    def setup_tickets_tab(self):
        layout = QVBoxLayout(self.tab_tickets)

        cards_layout = QHBoxLayout()
        self.card_total = self.create_kpi_card("Total Logged", "0", "#334155")
        self.card_open = self.create_kpi_card("Pending / Open", "0", "#d97706")
        self.card_in_progress = self.create_kpi_card("In Progress", "0", "#0284c7")
        self.card_resolved = self.create_kpi_card("Resolved", "0", "#16a34a")

        cards_layout.addWidget(self.card_total)
        cards_layout.addWidget(self.card_open)
        cards_layout.addWidget(self.card_in_progress)
        cards_layout.addWidget(self.card_resolved)
        layout.addLayout(cards_layout)

        toolbar = QHBoxLayout()

        ref_btn = QPushButton("🔄 Refresh DB")
        ref_btn.setStyleSheet("font-weight: bold; padding: 6px 12px;")
        ref_btn.clicked.connect(self.refresh_all_data)
        toolbar.addWidget(ref_btn)

        toolbar.addWidget(QLabel("Status:"))
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All Statuses", "Open", "In Progress", "Awaiting Response", "Resolved", "Closed"])
        self.status_filter.currentTextChanged.connect(self.apply_table_filters)
        toolbar.addWidget(self.status_filter)

        toolbar.addWidget(QLabel("Category:"))
        self.cat_filter = QComboBox()
        self.cat_filter.addItems(["All Categories"])
        self.cat_filter.currentTextChanged.connect(self.apply_table_filters)
        toolbar.addWidget(self.cat_filter)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search ID, verified email, location, submitter...")
        self.search_input.textChanged.connect(self.apply_table_filters)
        toolbar.addWidget(self.search_input)

        export_btn = QPushButton("📥 Export Records")
        export_btn.setStyleSheet("background-color: #4f46e5; color: white; font-weight: bold; padding: 6px 12px;")
        export_btn.clicked.connect(self.show_export_menu)
        toolbar.addWidget(export_btn)

        layout.addLayout(toolbar)

        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSortingEnabled(True)
        self.table.cellDoubleClicked.connect(self.open_update_dialog)
        layout.addWidget(self.table)

        act_bar = QHBoxLayout()
        update_btn = QPushButton("✏️ Update Selected Ticket")
        update_btn.setStyleSheet("background-color: #0284c7; color: white; font-weight: bold; padding: 8px 16px;")
        update_btn.clicked.connect(self.open_update_dialog_from_selection)
        act_bar.addWidget(update_btn)

        email_quick_btn = QPushButton("✉️ Dispatch Direct Email")
        email_quick_btn.setStyleSheet("background-color: #0d9488; color: white; font-weight: bold; padding: 8px 16px;")
        email_quick_btn.clicked.connect(self.jump_to_email_tab)
        act_bar.addWidget(email_quick_btn)

        layout.addLayout(act_bar)

    def create_kpi_card(self, title, init_val, bg_color):
        frame = QFrame()
        frame.setStyleSheet(f"background-color: {bg_color}; color: white; border-radius: 8px; padding: 10px;")
        vbox = QVBoxLayout(frame)
        lbl_title = QLabel(title)
        lbl_title.setFont(QFont("Arial", 9))
        lbl_val = QLabel(init_val)
        lbl_val.setFont(QFont("Arial", 18, QFont.Bold))
        lbl_val.setObjectName("value_label")
        vbox.addWidget(lbl_title)
        vbox.addWidget(lbl_val)
        return frame

    def update_kpi_card(self, card_widget, new_val):
        lbl = card_widget.findChild(QLabel, "value_label")
        if lbl:
            lbl.setText(str(new_val))

    def setup_analytics_tab(self):
        layout = QVBoxLayout(self.tab_analytics)
        self.fig = Figure(figsize=(10, 6))
        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

    def render_analytics_charts(self):
        self.fig.clear()
        if self.df.empty:
            ax = self.fig.add_subplot(111)
            ax.text(0.5, 0.5, "No ticket records available.", ha='center', va='center', fontsize=14)
            self.canvas.draw()
            return

        ax1 = self.fig.add_subplot(121)
        status_counts = self.df['status'].value_counts()
        colors = ['#f59e0b', '#0284c7', '#16a34a', '#6b7280', '#ef4444']
        ax1.pie(status_counts, labels=status_counts.index, autopct='%1.1f%%', colors=colors[:len(status_counts)], startangle=140)
        ax1.set_title("Status Distribution", fontsize=12, fontweight='bold')

        ax2 = self.fig.add_subplot(122)
        cat_counts = self.df['category'].value_counts()
        cat_counts.plot(kind='barh', ax=ax2, color='#4f46e5')
        ax2.set_title("Issues by Category", fontsize=12, fontweight='bold')
        ax2.set_xlabel("Count")
        ax2.invert_yaxis()

        self.fig.tight_layout()
        self.canvas.draw()

    def setup_email_tab(self):
        layout = QVBoxLayout(self.tab_email)

        form_group = QGroupBox("Integrated Notification Dispatcher")
        grid = QGridLayout(form_group)

        grid.addWidget(QLabel("Select Ticket:"), 0, 0)
        self.email_ticket_combo = QComboBox()
        self.email_ticket_combo.currentIndexChanged.connect(self.populate_email_template)
        grid.addWidget(self.email_ticket_combo, 0, 1)

        grid.addWidget(QLabel("Respondent Email:"), 1, 0)
        self.email_to_input = QLineEdit()
        grid.addWidget(self.email_to_input, 1, 1)

        grid.addWidget(QLabel("Status Preset Template:"), 2, 0)
        self.email_template_combo = QComboBox()
        self.email_template_combo.addItems([
            "Custom Message",
            "Initiated / Work In Progress",
            "Resolved & Closed",
            "Information Needed from Submitter"
        ])
        self.email_template_combo.currentTextChanged.connect(self.populate_email_template)
        grid.addWidget(self.email_template_combo, 2, 1)

        grid.addWidget(QLabel("Subject:"), 3, 0)
        self.email_subject_input = QLineEdit()
        grid.addWidget(self.email_subject_input, 3, 1)

        grid.addWidget(QLabel("Email Body:"), 4, 0)
        self.email_body_input = QTextEdit()
        grid.addWidget(self.email_body_input, 4, 1)

        send_btn = QPushButton("🚀 Send Email Now")
        send_btn.setStyleSheet("background-color: #2563eb; color: white; font-weight: bold; font-size: 14px; padding: 10px;")
        send_btn.clicked.connect(self.dispatch_email)
        grid.addWidget(send_btn, 5, 1)

        layout.addWidget(form_group)

    def populate_email_template(self):
        combo_text = self.email_ticket_combo.currentText()
        if not combo_text or self.df.empty:
            return

        ticket_id = combo_text.split(" - ")[0]
        matching = self.df[self.df['ticket_id'] == ticket_id]
        if matching.empty:
            return

        row = matching.iloc[0]
        email_addr = row.get('verified_email') or row.get('submitter_email') or ""
        self.email_to_input.setText(str(email_addr))

        template = self.email_template_combo.currentText()
        subj_val = str(row.get('subject') or 'Maintenance Issue')
        full_name = str(row.get('full_name') or 'Submitter')
        block = str(row.get('block') or '')
        loc = str(row.get('specific_location') or '')
        subcat = str(row.get('sub_category') or '')
        assigned = str(row.get('assigned_to') or 'Facility Team')
        notes = str(row.get('resolution_notes') or 'Issue resolved.')

        if template == "Initiated / Work In Progress":
            self.email_subject_input.setText(f"[{ticket_id}] Request Work Initiated")
            self.email_body_input.setText(
                f"Hello {full_name},\n\n"
                f"Your maintenance request ({ticket_id}) regarding '{subj_val}' at "
                f"{block} - {loc} has been initiated.\n\n"
                f"Assigned Technician: {assigned}\n\n"
                f"Regards,\nFacility Management\n{SCHOOL_PREFIX} International School"
            )
        elif template == "Resolved & Closed":
            self.email_subject_input.setText(f"[{ticket_id}] Request Resolved")
            self.email_body_input.setText(
                f"Hello {full_name},\n\n"
                f"Your maintenance request ({ticket_id}) has been marked as RESOLVED.\n\n"
                f"• Location: {block} - {loc}\n"
                f"• Issue: {subcat}\n"
                f"• Notes: {notes}\n\n"
                f"Regards,\nFacility Management\n{SCHOOL_PREFIX} International School"
            )
        elif template == "Information Needed from Submitter":
            self.email_subject_input.setText(f"[{ticket_id}] Additional Information Required")
            self.email_body_input.setText(
                f"Hello {full_name},\n\n"
                f"Regarding ticket {ticket_id}, our team requires additional details to proceed.\n\n"
                f"Please reply to this email regarding: {subj_val}.\n\n"
                f"Regards,\nFacility Management\n{SCHOOL_PREFIX} International School"
            )

    def dispatch_email(self):
        to_addr = self.email_to_input.text().strip()
        subj = self.email_subject_input.text().strip()
        body = self.email_body_input.toPlainText().strip()

        if not to_addr or not subj or not body:
            QMessageBox.warning(self, "Missing Fields", "Complete Email Address, Subject, and Body.")
            return

        ok, msg = send_smtp_email(to_addr, subj, body)
        if ok:
            QMessageBox.information(self, "Email Sent", f"Notification dispatched to {to_addr}.")
        else:
            QMessageBox.critical(self, "Dispatch Failed", f"Could not send email: {msg}")

    def refresh_all_data(self):
        self.df = fetch_tickets_dataframe()

        total_cnt = len(self.df)
        open_cnt = len(self.df[self.df['status'] == 'Open']) if not self.df.empty else 0
        prog_cnt = len(self.df[self.df['status'] == 'In Progress']) if not self.df.empty else 0
        res_cnt = len(self.df[self.df['status'] == 'Resolved']) if not self.df.empty else 0

        self.update_kpi_card(self.card_total, total_cnt)
        self.update_kpi_card(self.card_open, open_cnt)
        self.update_kpi_card(self.card_in_progress, prog_cnt)
        self.update_kpi_card(self.card_resolved, res_cnt)

        curr_cat = self.cat_filter.currentText()
        self.cat_filter.clear()
        self.cat_filter.addItem("All Categories")
        if not self.df.empty and 'category' in self.df.columns:
            for c in sorted(self.df['category'].dropna().unique()):
                self.cat_filter.addItem(str(c))
        self.cat_filter.setCurrentText(curr_cat if curr_cat else "All Categories")

        self.email_ticket_combo.clear()
        if not self.df.empty:
            for _, r in self.df.iterrows():
                subj_str = str(r.get('subject') or 'No Subject')
                self.email_ticket_combo.addItem(f"{r['ticket_id']} - {r['full_name']} ({subj_str})")

        self.apply_table_filters()
        self.render_analytics_charts()

    def apply_table_filters(self):
        if self.df.empty:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            return

        filtered = self.df.copy()

        st = self.status_filter.currentText()
        if st != "All Statuses":
            filtered = filtered[filtered['status'] == st]

        cat = self.cat_filter.currentText()
        if cat != "All Categories":
            filtered = filtered[filtered['category'] == cat]

        srch = self.search_input.text().lower().strip()
        if srch:
            filtered = filtered[filtered.astype(str).apply(lambda r: r.str.lower().str.contains(srch).any(), axis=1)]

        cols_to_show = ['ticket_id', 'verified_email', 'priority', 'status', 'block', 'specific_location', 'category', 'sub_category', 'full_name', 'department', 'timestamp']
        cols_to_show = [c for c in cols_to_show if c in filtered.columns]
        display_df = filtered[cols_to_show]

        self.table.setRowCount(len(display_df))
        self.table.setColumnCount(len(cols_to_show))
        self.table.setHorizontalHeaderLabels([c.replace('_', ' ').title() for c in cols_to_show])

        for i, (_, row) in enumerate(display_df.iterrows()):
            for j, col_name in enumerate(cols_to_show):
                val = row[col_name]
                item = QTableWidgetItem(str(val if pd.notna(val) else ""))
                
                if col_name == 'status':
                    status_val = str(val)
                    if status_val == 'Open':
                        item.setBackground(QColor('#fef3c7'))
                    elif status_val == 'In Progress':
                        item.setBackground(QColor('#e0f2fe'))
                    elif status_val == 'Resolved':
                        item.setBackground(QColor('#dcfce7'))

                if col_name == 'priority' and str(val).lower() == 'urgent':
                    item.setForeground(QColor('#dc2626'))
                    item.setFont(QFont("Arial", 9, QFont.Bold))

                self.table.setItem(i, j, item)

        self.table.resizeColumnsToContents()

    def open_update_dialog_from_selection(self):
        curr_row = self.table.currentRow()
        if curr_row < 0:
            QMessageBox.information(self, "Select Ticket", "Please select a ticket row first.")
            return
        self.open_update_dialog(curr_row, 0)

    def open_update_dialog(self, row, col):
        ticket_id = self.table.item(row, 0).text()
        matching = self.df[self.df['ticket_id'] == ticket_id]
        if matching.empty:
            return

        t_data = matching.iloc[0].to_dict()
        dlg = UpdateStatusDialog(t_data, self)
        if dlg.exec_() == QDialog.Accepted:
            self.refresh_all_data()

    def jump_to_email_tab(self):
        curr_row = self.table.currentRow()
        if curr_row >= 0:
            t_id = self.table.item(curr_row, 0).text()
            for idx in range(self.email_ticket_combo.count()):
                if self.email_ticket_combo.itemText(idx).startswith(t_id):
                    self.email_ticket_combo.setCurrentIndex(idx)
                    break
        self.tabs.setCurrentIndex(2)

    def show_export_menu(self):
        if self.df.empty:
            QMessageBox.warning(self, "No Data", "There are no ticket records to export.")
            return

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Export Data")
        msg_box.setText("Choose an export format for ticket records:")
        
        btn_excel = msg_box.addButton("Excel (.xlsx)", QMessageBox.ActionRole)
        btn_csv = msg_box.addButton("CSV (.csv)", QMessageBox.ActionRole)
        btn_html = msg_box.addButton("Printable HTML Report", QMessageBox.ActionRole)
        msg_box.addButton(QMessageBox.Cancel)

        msg_box.exec_()
        clicked = msg_box.clickedButton()

        if clicked == btn_excel:
            self.export_to_excel()
        elif clicked == btn_csv:
            self.export_to_csv()
        elif clicked == btn_html:
            self.export_to_html_report()

    def export_to_excel(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export to Excel", "Maintenance_Tickets.xlsx", "Excel Files (*.xlsx)")
        if path:
            try:
                self.df.to_excel(path, index=False)
                QMessageBox.information(self, "Success", f"Data exported to:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", str(e))

    def export_to_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export to CSV", "Maintenance_Tickets.csv", "CSV Files (*.csv)")
        if path:
            try:
                self.df.to_csv(path, index=False)
                QMessageBox.information(self, "Success", f"Data exported to:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", str(e))

    def export_to_html_report(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export HTML Report", "Maintenance_Report.html", "HTML Files (*.html)")
        if path:
            try:
                html_content = f"""
                <html>
                <head>
                    <title>School Maintenance Audit</title>
                    <style>
                        body {{ font-family: Arial, sans-serif; margin: 20px; }}
                        h2 {{ color: #1e3a8a; }}
                        table {{ border-collapse: collapse; width: 100%; margin-top: 15px; }}
                        th, td {{ border: 1px solid #cbd5e1; padding: 8px; text-align: left; font-size: 12px; }}
                        th {{ background-color: #1e293b; color: white; }}
                        tr:nth-child(even) {{ background-color: #f8fafc; }}
                    </style>
                </head>
                <body>
                    <h2>Facility Maintenance Audit Report</h2>
                    <p><b>Generated On:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
                    <p><b>Total Tickets Logged:</b> {len(self.df)}</p>
                    {self.df[['ticket_id', 'verified_email', 'priority', 'status', 'category', 'sub_category', 'block', 'specific_location', 'full_name', 'timestamp']].to_html(index=False, classes='table')}
                </body>
                </html>
                """
                with open(path, "w", encoding="utf-8") as f:
                    f.write(html_content)
                
                webbrowser.open(f"file://{os.path.abspath(path)}")
                QMessageBox.information(self, "Success", f"Report opened in browser:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Export Error", str(e))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())