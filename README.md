# School Maintenance Command Centre

A PyQt5-based desktop application for managing school facility maintenance tickets. Features automated Google Form ingestion, email notifications, analytics dashboards, and SLA tracking.

> This is a generic, organisation-agnostic template. All credentials, sheet URLs, logos and organisation names are placeholders that you replace with your own.

## Features

- **Ticket Management**: Create, update, filter, and export maintenance tickets
- **Automated Ingestion**: Background daemon polls Google Forms CSV export for new submissions
- **Email Notifications**: Configurable templates for 6 notification lifecycle events (registration, admin alert, work initiated, resolved, closed, info needed)
- **Analytics Hub**: 5 chart types (Overview, Category, Timeline, SLA, Heatmap) with date-range and granularity filters
- **SLA Tracking**: Automatic breach detection with hourly sweep
- **Settings UI**: Configure SMTP, templates, data source, SLA thresholds, and branding
- **Cross-platform**: Builds for macOS (.app), Windows (.exe), and Linux

## Quick Start

### Prerequisites

- Python 3.10+
- Google Account with Gmail (for SMTP) or another SMTP provider
- Google Form linked to a Google Sheet (published as CSV)

### Installation

```bash
git clone <your-repo-url>
cd school-maintenance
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
mkdir -p ~/Library/Application\ Support/SchoolMaintenance
cp school_settings.example.json ~/Library/Application\ Support/SchoolMaintenance/school_settings.json
```

Then edit `school_settings.json`:

```json
{
  "sender_email": "your-email@example.com",
  "sender_password": "your-gmail-app-password",
  "admin_email": "admin-email@domain.com",
  "csv_url": "https://docs.google.com/spreadsheets/d/e/YOUR_SHEET_ID/pub?output=csv",
  "school_prefix": "SCHOOL",
  "poll_interval": 10
}
```

**Important**: For Gmail, use an [App Password](https://support.google.com/accounts/answer/185833), not your regular account password.

You can also configure everything from inside the app under **Settings → Email Config** and **Settings → Data Source**.

### Preparing the Google Form

The ingestion expects these columns, in this order:

| # | Column | # | Column |
|---|--------|---|--------|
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

Publish the sheet as CSV: **File → Share → Publish to web → CSV format**, then paste the URL into `csv_url`.

### Running

```bash
# Main GUI application
python3 School_Maintenance_App.py

# Background ingestion daemon (separate terminal)
python3 background_fetcher.py
```

### Building Standalone Executables

```bash
python3 build_app.py
```

Output appears in `dist/`:
- macOS: `SchoolMaintenance.app`
- Windows: `SchoolMaintenance.exe`
- Linux: `SchoolMaintenance`

## Project Structure

```
├── School_Maintenance_App.py       # Main GUI application
├── background_fetcher.py            # Background ingestion daemon
├── admin_app.py                     # Standalone admin dashboard
├── init_db.py                       # Database schema initialisation
├── build_app.py                     # PyInstaller build script
├── SchoolMaintenance.spec           # PyInstaller spec (macOS)
├── Requirements.txt                 # Python dependencies
├── school_settings.example.json     # Settings template (placeholders only)
├── splash.png                       # Launch screen image
├── logo_1024.png                    # App logo (1024x1024 source)
├── logo.icns / logo.ico             # Platform icon files
├── entitlements.plist               # macOS sandbox entitlements
└── bckup.py                         # Local backup copy (not committed)
```

## Settings Reference

| Key | Description |
|-----|-------------|
| `sender_email` | SMTP sender address |
| `sender_password` | SMTP password / App Password |
| `admin_email` | Recipient for admin alerts |
| `csv_url` | Published Google Sheet CSV URL |
| `school_prefix` | Prefix used in ticket IDs and email templates |
| `poll_interval` | Background poll interval in seconds |
| `logo_path` | Path to the logo image |
| `sla` | SLA hours per priority: Urgent / High / Medium / Low |
| `templates` | Email templates using `{variable}` placeholders |

## Template Variables

Available in all email templates:

```
{ticket_id}, {full_name}, {subject}, {block}, {specific_location},
{priority}, {priority_upper}, {department}, {designation}, {emp_code},
{category}, {sub_category}, {description}, {verified_email},
{assigned_to}, {resolution_notes}, {school_prefix}
```

## Branding

The shipped `logo_1024.png`, `logo.icns`, `logo.ico` and `splash.png` are generic placeholders. Replace them with your own artwork (keeping the same filenames) or point `logo_path` at your own image via Settings.

## License

MIT License — free to use and modify for your organisation's needs.

## Security Notes

- **Never commit real credentials.** `school_settings.json` is git-ignored; only `school_settings.example.json` (placeholders) belongs in the repository.
- Use an App Password or OAuth instead of a real account password.
- Rotate any credential that has ever been committed to a public repository.
- The database (`maintenance.db`) stores requester names, emails and employee codes — treat it as sensitive and keep it out of version control.
