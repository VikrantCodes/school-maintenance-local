import sqlite3

def init_db():
    conn = sqlite3.connect('maintenance.db')
    c = conn.cursor()

    # Tickets Table - Schema for Google Form with Verified Email & Dedicated Mail Flags
    c.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            ticket_id TEXT PRIMARY KEY,
            timestamp TEXT,
            verified_email TEXT,
            full_name TEXT,
            designation TEXT,
            emp_code TEXT,
            department TEXT,
            subject TEXT,
            block TEXT,
            room_type TEXT,
            specific_location TEXT,
            priority TEXT,
            category TEXT,
            sub_category TEXT,
            description TEXT,
            attachments TEXT,
            submitter_email TEXT,
            status TEXT,
            assigned_to TEXT,
            last_updated TEXT,
            resolution_notes TEXT,
            resolution_date TEXT,
            sla_breach INTEGER DEFAULT 0,
            reply_count INTEGER DEFAULT 0,
            mail_respondent_registered_sent INTEGER DEFAULT 0,
            mail_admin_registered_sent INTEGER DEFAULT 0,
            mail_initiated_sent INTEGER DEFAULT 0,
            mail_resolved_sent INTEGER DEFAULT 0,
            mail_closed_sent INTEGER DEFAULT 0
        )
    ''')

    # Conversations Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT,
            timestamp TEXT,
            direction TEXT,
            sender_name TEXT,
            email_body TEXT,
            attachments TEXT,
            reply_count INTEGER
        )
    ''')

    # Audit Log Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            ticket_id TEXT,
            old_status TEXT,
            new_status TEXT,
            admin_note TEXT
        )
    ''')

    # Analytics Cache Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS analytics_cache (
            metric TEXT PRIMARY KEY,
            value TEXT,
            timestamp TEXT
        )
    ''')

    # Config Table for persistent polling state
    c.execute('''
        CREATE TABLE IF NOT EXISTS config (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    conn.commit()
    conn.close()
    print("Database 'maintenance.db' initialized with single-dispatch flags and verified email schema.")

if __name__ == '__main__':
    init_db()