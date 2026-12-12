# School Maintenance Command Centre

Facility maintenance ticketing dashboard for schools and campuses — a PyQt5 desktop application for logging, tracking, dispatching and reporting on maintenance requests.

Features automated Google Form ingestion, email notifications, analytics dashboards, and SLA tracking.

## Screenshots

### Ticket Operations

Live dashboard with KPI cards, filters and the full ticket register. Rows can be multi-selected for bulk status updates, and double-clicking a row opens the complete ticket detail view.

![Ticket Operations dashboard](docs/screenshots/01-ticket-operations.png)

### Analytics — Overview

Status distribution, priority breakdown and the busiest departments, all filtered by the date range and granularity controls above the chart.

![Analytics overview](docs/screenshots/02-analytics-overview.png)

### Analytics — Timeline

Tickets logged per period alongside the cumulative curve.

![Analytics timeline](docs/screenshots/03-analytics-timeline.png)

### Analytics — SLA & Resolution

SLA breaches grouped by category, plus the distribution of hours-to-resolve across all closed tickets.

![SLA and resolution analytics](docs/screenshots/04-analytics-sla-resolution.png)

### Email Dispatcher

Pick a ticket, choose a template, preview the rendered message and dispatch it. Every lifecycle event (registered, admin alert, work initiated, resolved, closed, information needed) has its own editable template.

![Email dispatcher](docs/screenshots/05-email-dispatcher.png)

### Settings — Email Config

SMTP credentials, admin recipient and the Google Form CSV source, with a one-click connection test.

![Email configuration settings](docs/screenshots/06-settings-email-config.png)

### Settings — Email Templates

All six notification templates, editable in place, with the available placeholder variables listed alongside.

![Email template settings](docs/screenshots/07-settings-email-templates.png)

### Daemon Log

Live output from the background ingestion daemon — new submissions detected, tickets ingested, SLA breaches flagged and the hourly sweep.

![Daemon log](docs/screenshots/08-daemon-log.png)

> Screenshots are generated from `tools/generate_screenshots.py`, which runs the real application against an isolated configuration with synthetic demo data and a local CSV feed. No institution, staff or ticket data is included.

## Features

- **Ticket Management**: Create, update, filter, bulk-update, and export maintenance tickets
- **Automated Ingestion**: Background daemon polls Google Forms CSV export for new submissions
- **Email Notifications**: Configurable templates for 6 notification lifecycle events
- **Analytics Hub**: 5 chart types (Overview, Category, Timeline, SLA, Heatmap) with date-range and granularity filters
- **SLA Tracking**: Automatic breach detection with hourly sweep
- **Audit Trail**: Every status change recorded with old/new status and admin notes
- **Settings UI**: Configure SMTP, templates, data source, SLA thresholds, and branding
- **Cross-platform**: Builds for macOS (.app), Windows (.exe), and Linux

## Quick Start

### Prerequisites

- Python 3.10+
- Google Account with Gmail (for SMTP) — or another SMTP provider
- Google Form linked to a Google Sheet (published as CSV)

### Installation

```bash
git clone https://github.com/VikrantCodes/school-maintenance-local.git
cd school-maintenance-local
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r Requirements.txt
```

### Configuration

The app reads its settings from a JSON file in your OS app-data directory (created automatically on first run):

| OS | Path |
|----|------|
| macOS | `~/Library/Application Support/SchoolMaintenance/school_settings.json` |
| Windows | `%APPDATA%\SchoolMaintenance\school_settings.json` |
| Linux | `~/.local/share/SchoolMaintenance/school_settings.json` |

Copy the template and fill in your details:

```bash
# macOS
mkdir -p "$HOME/Library/Application Support/SchoolMaintenance"
cp school_settings.example.json "$HOME/Library/Application Support/SchoolMaintenance/school_settings.json"
```

```powershell
# Windows (PowerShell)
New-Item -ItemType Directory -Force "$env:APPDATA\SchoolMaintenance"
Copy-Item school_settings.example.json "$env:APPDATA\SchoolMaintenance\school_settings.json"
```

```bash
# Linux
mkdir -p "$HOME/.local/share/SchoolMaintenance"
cp school_settings.example.json "$HOME/.local/share/SchoolMaintenance/school_settings.json"
```

Then edit `school_settings.json`:

```json
{
  "sender_email": "YOUR_SENDER_EMAIL@example.com",
  "sender_password": "YOUR_APP_PASSWORD_HERE",
  "admin_email": "YOUR_ADMIN_EMAIL@example.com",
  "csv_url": "https://docs.google.com/spreadsheets/d/e/YOUR_SHEET_ID/pub?output=csv",
  "school_prefix": "SCHOOL",
  "poll_interval": 10,
  "logo_path": "logo_1024.png",
  "sla": {
    "Urgent": 5,
    "High": 24,
    "Medium": 72,
    "Low": 168
  }
}
```

`school_prefix` is the short code that prefixes every ticket ID and appears in email subjects — set it to your own institution code (for example `SCH`, `ACME`, `XYZ`) and it is used everywhere automatically.

> **Keep `sender_password` and `csv_url` out of version control.** `school_settings.json` is git-ignored for exactly this reason. The App Password is a live credential for the sender's account, and the published CSV URL grants anonymous read access to form responses containing staff names, emails and employee codes. Both live only in the local app-data file — the committed `school_settings.example.json` carries placeholders for them.

**Important**: For Gmail, use an [App Password](https://support.google.com/accounts/answer/185833), not your regular account password. The app authenticates over SMTP on `smtp.gmail.com:587` with STARTTLS.

You can also configure everything from inside the app under **Settings → Email Config** and **Settings → Data Source**.

### Preparing the Google Form

The ingestion reads the published CSV **positionally**, so only the column *order* matters — the header text can be anything you like. These are the fields each column carries:

| # | Field | # | Field |
|---|-------|---|-------|
| 1 | Timestamp | 11 | Priority (Urgent/High/Medium/Low) |
| 2 | Verified Email | 12 | Category |
| 3 | Full Name | 13-17 | Sub-Category (branching — only one populated) |
| 4 | Designation | 18 | Description |
| 5 | Emp Code | 19 | Attachments |
| 6 | Department | 20 | Submitter Email |
| 7 | Subject | | |
| 8 | Block | | |
| 9 | Room Type | | |
| 10 | Specific Location | | |

The Timestamp column should use the form's default `DD/MM/YYYY HH:MM:SS` format. ISO-8601 timestamps are also accepted.

> If you rename or reorder columns in the form, update the mapping in `School_Maintenance_App.py` (`FetcherThread._process`) and `background_fetcher.py` to match — both read by position, not by header name.

Publish the sheet as CSV: **File → Share → Publish to web → CSV format**, then paste the URL into `csv_url`.

### Running

```bash
# Main GUI application
python3 School_Maintenance_App.py

# Background ingestion daemon (separate terminal)
python3 background_fetcher.py
```

The daemon polls the CSV every `poll_interval` seconds, ingests new rows, and sends the registration/admin notification emails. It also runs an hourly SLA sweep that flags breached tickets and emails the admin.

### Building Standalone Executables

```bash
python3 build_app.py
```

Output appears in `dist/`:
- macOS: `SchoolMaintenance.app`
- Windows: `SchoolMaintenance.exe`
- Linux: `SchoolMaintenance`

## Project Structure

Files committed to the repository:

```
├── School_Maintenance_App.py       # Main GUI application
├── background_fetcher.py            # Background ingestion daemon
├── admin_app.py                     # Standalone admin dashboard
├── init_db.py                       # Database schema initialisation
├── build_app.py                     # PyInstaller build script
├── SchoolMaintenance.spec           # PyInstaller spec (macOS)
├── tools/
│   └── generate_screenshots.py      # Regenerates docs/screenshots/ from demo data
├── docs/
│   └── screenshots/                 # Application screenshots used in this README
├── Requirements.txt                 # Python dependencies
├── school_settings.example.json     # Settings template (placeholders only)
├── splash.png                       # Launch screen image
├── logo_1024.png                    # App logo (1024x1024 source)
├── logo.icns / logo.ico             # Platform icon files
├── entitlements.plist               # macOS sandbox entitlements
├── .gitignore
└── README.md
```

Local-only (git-ignored, not in the repository):

| Path | Contents |
|------|----------|
| `bckup.py` | Local backup copy of the main application |
| `build/`, `dist/` | PyInstaller build output |
| `Release/` | Packaged installers and user guides |
| `school_settings.json` | Live configuration with credentials |
| `maintenance.db` | SQLite database of tickets, conversations and audit log |

## Settings Reference

| Key | Description | Default |
|-----|-------------|---------|
| `sender_email` | SMTP sender address | `YOUR_SENDER_EMAIL@example.com` |
| `sender_password` | SMTP password / App Password | `YOUR_APP_PASSWORD_HERE` |
| `admin_email` | Recipient for admin and SLA-breach alerts | `YOUR_ADMIN_EMAIL@example.com` |
| `csv_url` | Published Google Sheet CSV URL | `YOUR_SHEET_ID` placeholder |
| `school_prefix` | Prefix used in ticket IDs and email templates | `SCHOOL` |
| `poll_interval` | Background poll interval in seconds | `10` |
| `logo_path` | Path to the logo image | `logo_1024.png` |
| `sla` | SLA hours per priority | see below |
| `templates` | Email templates using `{variable}` placeholders | built-in defaults |

### SLA defaults

| Priority | Response window |
|----------|-----------------|
| Urgent | 5 hours |
| High | 24 hours |
| Medium | 72 hours |
| Low | 168 hours (7 days) |

Tickets breaching their window are flagged in the dashboard and trigger an email to `admin_email`.

## Template Variables

Available in all email templates:

```
{ticket_id}, {full_name}, {subject}, {block}, {specific_location},
{priority}, {priority_upper}, {department}, {designation}, {emp_code},
{category}, {sub_category}, {description}, {verified_email},
{assigned_to}, {resolution_notes}, {school_prefix}
```

## Branding

The `logo_1024.png`, `logo.icns`, `logo.ico` and `splash.png` committed here are **generic placeholders**, so the public repository carries no third-party artwork.

For a live deployment, install your own logo outside the repository:

```bash
cp /path/to/your/logo.png "$HOME/Library/Application Support/SchoolMaintenance/logo.png"
```

and reference it from `school_settings.json`:

```json
{
  "logo_path": "/Users/<you>/Library/Application Support/SchoolMaintenance/logo.png"
}
```

The logo appears in the app header, as the window/taskbar icon, and can be re-pointed at any image at runtime via **Settings → Appearance**. Replacing the placeholder files in the repository root also works, since `build_app.py` bundles `logo.icns`, `logo.ico` and `splash.png` directly into the packaged executable.

## Regenerating the Screenshots

```bash
pip install -r Requirements.txt
python3 tools/generate_screenshots.py
```

The script runs the real application against a throwaway configuration containing synthetic tickets and a local CSV feed, then writes fresh images into `docs/screenshots/`.

## Security Notes

- **Never commit real credentials.** `school_settings.json` is git-ignored; only `school_settings.example.json` (placeholders) belongs in the repository.
- Use an App Password or OAuth instead of a real account password.
- Rotate any credential that has ever been committed to a public repository.
- The database (`maintenance.db`) stores requester names, emails and employee codes — treat it as sensitive and keep it out of version control.
- The published Google Sheet CSV URL is effectively a read-only API for form responses. Do not paste it into public documentation.

## License

MIT License — free to use and modify for your organisation's needs.
