#!/usr/bin/env python3
# background_fetcher.py - Automated Form Ingestion & Dispatch Daemon

import requests
import pandas as pd
import sqlite3
import smtplib
from email.mime.text import MIMEText
from datetime import datetime
import time
import io
import os

# PLACEHOLDER CONFIG — replace with your own credentials before running.
CSV_URL = "https://docs.google.com/spreadsheets/d/e/YOUR_SHEET_ID/pub?output=csv"
SLEEP_INTERVAL = 10

SENDER_EMAIL = "YOUR_SENDER_EMAIL@example.com"
SENDER_PASSWORD = "YOUR_APP_PASSWORD_HERE"
ADMIN_EMAIL = "YOUR_ADMIN_EMAIL@example.com"
SCHOOL_PREFIX = "SCHOOL"

SLA = {
    'Urgent': 5,
    'High': 24,
    'Medium': 72,
    'Low': 168
}

def get_db():
    return sqlite3.connect('maintenance.db')

def get_last_processed():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT value FROM config WHERE key='last_form_index'")
    row = c.fetchone()
    conn.close()
    return int(row[0]) if row else -1

def set_last_processed(index):
    conn = get_db()
    c = conn.cursor()
    c.execute("REPLACE INTO config (key, value) VALUES ('last_form_index', ?)", (str(index),))
    conn.commit()
    conn.close()

def safe_get(row, idx, default=""):
    try:
        val = row.iloc[idx] if hasattr(row, 'iloc') else row[idx]
        if pd.isna(val):
            return default
        return str(val).strip()
    except (IndexError, KeyError):
        return default

def send_email(to, subject, body):
    if not SENDER_EMAIL or not SENDER_PASSWORD or not to:
        print(f"[Email Skipped] {subject} -> {to}")
        return False
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = SENDER_EMAIL
    msg['To'] = to
    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)
        server.quit()
        print(f"-> Email sent successfully to {to}")
        return True
    except Exception as e:
        print(f"-> Email error: {e}")
        return False

def generate_ticket_id(conn):
    c = conn.cursor()
    year = datetime.now().year
    c.execute("SELECT ticket_id FROM tickets WHERE ticket_id LIKE ?", (f'{SCHOOL_PREFIX}-{year}-%',))
    existing = c.fetchall()
    max_num = max([int(tid[0].split('-')[2]) for tid in existing if len(tid[0].split('-')) == 3], default=0)
    return f"{SCHOOL_PREFIX}-{year}-{str(max_num + 1).zfill(4)}"

def process_new_submissions():
    try:
        response = requests.get(CSV_URL, timeout=15)
        response.raise_for_status()
        df = pd.read_csv(io.StringIO(response.text))
    except Exception as e:
        print(f"CSV fetch error: {e}")
        return

    if df.empty:
        return

    last_index = get_last_processed()
    total_rows = len(df)

    if last_index >= total_rows - 1:
        return

    print(f"Found {total_rows - 1 - last_index} new submission(s). Ingesting...")
    conn = get_db()
    c = conn.cursor()

    for idx in range(last_index + 1, total_rows):
        row = df.iloc[idx]
        
        # 20-Column Schema mapping
        timestamp = safe_get(row, 0, datetime.now().isoformat())
        verified_email = safe_get(row, 1)
        full_name = safe_get(row, 2, "Anonymous")
        designation = safe_get(row, 3)
        emp_code = safe_get(row, 4)
        department = safe_get(row, 5)
        subject = safe_get(row, 6, "No Subject")
        block = safe_get(row, 7)
        room_type = safe_get(row, 8)
        specific_location = safe_get(row, 9)
        priority = safe_get(row, 10, "Medium")
        category = safe_get(row, 11)
        
        # Consolidate dynamic branched sub-category (Cols 12 to 16)
        sub_category = ""
        for sub_col_idx in range(12, 17):
            val = safe_get(row, sub_col_idx)
            if val:
                sub_category = val
                break

        description = safe_get(row, 17)
        attachments = safe_get(row, 18)
        submitter_email = safe_get(row, 19)

        # Primary recipient prioritize verified email address
        primary_email = verified_email if verified_email else submitter_email
        ticket_id = generate_ticket_id(conn)

        # Insert ticket record with explicit 0 status for email flags
        c.execute('''
            INSERT INTO tickets (
                ticket_id, timestamp, verified_email, full_name, designation, emp_code, department,
                subject, block, room_type, specific_location, priority, category, sub_category,
                description, attachments, submitter_email, status, assigned_to, last_updated,
                resolution_notes, resolution_date, sla_breach, reply_count,
                mail_respondent_registered_sent, mail_admin_registered_sent,
                mail_initiated_sent, mail_resolved_sent, mail_closed_sent
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', '', ?, '', '', 0, 0, 0, 0, 0, 0, 0)
        ''', (
            ticket_id, timestamp, verified_email, full_name, designation, emp_code, department,
            subject, block, room_type, specific_location, priority, category, sub_category,
            description, attachments, submitter_email, datetime.now().isoformat()
        ))

        c.execute('''
            INSERT INTO audit_log (timestamp, ticket_id, old_status, new_status, admin_note)
            VALUES (?, ?, ?, ?, ?)
        ''', (datetime.now().isoformat(), ticket_id, 'New', 'Open', 'Ticket generated'))

        conn.commit()

        # Respondent Registration Email (Executes exactly once)
        if primary_email:
            resp_body = (f"Hello {full_name},\n\nYour maintenance request '{subject}' has been logged as {ticket_id}.\n"
                         f"Location: {block} - {specific_location}\nPriority: {priority}\n\n"
                         f"Our facility team will address this according to SLA parameters.\nThank you.")
            if send_email(primary_email, f"[{ticket_id}] Ticket Registered", resp_body):
                c.execute("UPDATE tickets SET mail_respondent_registered_sent = 1 WHERE ticket_id = ?", (ticket_id,))
                conn.commit()

        # Admin Registration Email (Executes exactly once)
        safe_prio_str = priority.upper() if priority else "MEDIUM"
        admin_body = (f"New {safe_prio_str} issue reported by {full_name} ({department}).\n"
                      f"Verified Email: {verified_email}\nLocation: {block} - {specific_location}\n"
                      f"Issue: {sub_category}\nDetails: {description}")
        if send_email(ADMIN_EMAIL, f"[{safe_prio_str}] {ticket_id} - {category}", admin_body):
            c.execute("UPDATE tickets SET mail_admin_registered_sent = 1 WHERE ticket_id = ?", (ticket_id,))
            conn.commit()

        set_last_processed(idx)
        print(f"[SUCCESS] Ingested Ticket ID: {ticket_id} ({full_name})")

    conn.close()

def hourly_tasks():
    conn = get_db()
    c = conn.cursor()
    now = datetime.now()
    
    c.execute("""
        SELECT ticket_id, timestamp, priority 
        FROM tickets 
        WHERE status IN ('Open', 'In Progress') 
          AND (sla_breach IS NULL OR sla_breach = 0)
    """)
    
    for ticket_id, ts_str, priority in c.fetchall():
        try:
            # Flexible date parsing that handles ISO, Google Form CSV, and locale date strings reliably
            submitted = pd.to_datetime(ts_str, dayfirst=True).to_pydatetime()
        except Exception:
            submitted = datetime.now()

        hours_elapsed = (now - submitted).total_seconds() / 3600
        threshold = SLA.get(priority, 72)
        
        # Only trigger SLA if elapsed hours genuinely exceeds the threshold
        if hours_elapsed > threshold:
            c.execute("UPDATE tickets SET sla_breach = 1 WHERE ticket_id = ?", (ticket_id,))
            safe_prio = priority.upper() if priority else "URGENT"
            send_email(ADMIN_EMAIL, f"[SLA BREACH] {ticket_id} Unresolved", f"Ticket {ticket_id} ({safe_prio}) has exceeded its {threshold}h SLA limit.")
            
    c.execute("DELETE FROM analytics_cache")
    c.execute("SELECT category, COUNT(*) FROM tickets GROUP BY category")
    for cat, count in c.fetchall():
        if cat:
            c.execute("INSERT INTO analytics_cache VALUES (?, ?, ?)", (f'Cat_{cat}', str(count), now.isoformat()))
        
    conn.commit()
    conn.close()

def main():
    print(f"{SCHOOL_PREFIX} Maintenance Daemon started. Polling CSV every {SLEEP_INTERVAL}s...")
    # Set initial timestamp to start time so hourly check doesn't immediately fire on rerun
    last_hourly = datetime.now()
    while True:
        try:
            process_new_submissions()
            now = datetime.now()
            if (now - last_hourly).total_seconds() >= 3600:
                hourly_tasks()
                last_hourly = now
            time.sleep(SLEEP_INTERVAL)
        except KeyboardInterrupt:
            print("\nDaemon stopped by user.")
            break
        except Exception as e:
            print(f"Loop error: {e}")
            time.sleep(10)

def main():
    print(f"{SCHOOL_PREFIX} Maintenance Daemon started. Polling CSV every {SLEEP_INTERVAL}s...")
    last_hourly = None
    while True:
        try:
            process_new_submissions()
            now = datetime.now()
            if not last_hourly or (now - last_hourly).total_seconds() >= 3600:
                hourly_tasks()
                last_hourly = now
            time.sleep(SLEEP_INTERVAL)
        except KeyboardInterrupt:
            print("\nDaemon stopped by user.")
            break
        except Exception as e:
            print(f"Loop error: {e}")
            time.sleep(10)

if __name__ == "__main__":
    main()