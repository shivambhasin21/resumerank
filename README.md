# AI-Based Resume Screening System

This is a college-level project: an AI-style resume screening prototype built with Flask.

## Features
- Upload resumes (PDF, DOCX, TXT)
- TF-IDF + skill-based scoring to rank candidates
- Job posting management
- Screening history and candidate detail view
- Recruiter login (session-based)

## Quick start
1. Create and activate a Python 3.12 venv (optional but recommended).
2. Install dependencies:

```powershell
cd G:\my_proj
g:\my_proj\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. Run the app:

```powershell
cd G:\my_proj
& "G:\my_proj\.venv\Scripts\python.exe" app.py
```

4. Open http://127.0.0.1:5000 and log in.

Default credentials:
- username: `admin`
- password: `admin123`

For deployment, set `FLASK_SECRET_KEY`, `APP_USERNAME`, and `APP_PASSWORD` environment variables instead of using the local demo defaults.

## Project structure
- `app.py` — main Flask app and scoring logic
- `templates/` — HTML templates (index, dashboard, login, jobs, history, candidate_detail, results)
- `static/styles.css` — styles
- `resume_screening.db` — SQLite DB (created at runtime)

## Notes for submission
- Include this README and `SYNOPSIS.md` with your project archive.
- Use `sample2.txt` for quick local testing of the screening feature.

## Next suggestions
- I can create a PDF synopsis, export slides for your viva, or help package this for submission.
