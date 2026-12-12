# ResumeRank: AI-Based Resume Screening System

ResumeRank ranks resumes against a job description and **explains every score**. A recruiter chooses a role, uploads several resumes (TXT, PDF or DOCX), and gets a ranked list with a score, a fit level, matched and missing skills, and a short suggestion for each candidate.

Built with Flask, SQLite and scikit-learn as a minor project by Shivam Bhasin and Mayank Thapliyal, supervised by Mr. Amit Malik.

![Landing page](docs/screenshots/landing.png)

## Features

- **Explained scoring.** One score made of four parts: skills (40%), experience (30%), education (20%) and TF-IDF semantic match (10%).
- **Relevance guard.** Experience and education count in full only when the required skills are found, so a long unrelated resume cannot rank well.
- **Four fit levels.** Excellent Fit (80+), Good Fit (65-79), Borderline (45-64), Reject (0-44).
- **Skill matching** over 117 skills with aliases (for example `js` and `javascript`), plus years of experience read from the resume.
- **Dashboard and history.** Every screening is saved per user and can be reopened without uploading again.
- **Roles page.** Ready-made job descriptions for Banking, IT, Commerce, and Politics and Public Policy.
- **Security.** Per-user data, salted password hashes, CSRF tokens, upload type and content checks, login lock-out after 5 failures, security headers, and uploaded files deleted as soon as their text is read.

| Ranked results | Dashboard |
|---|---|
| ![Results](docs/screenshots/results.png) | ![Dashboard](docs/screenshots/dashboard.png) |

## How scoring works

```
Final = 0.40 S + (0.30 E + 0.20 C) x R + 0.10 T
R     = 0.35 + 0.65 x (S / 100)
```

`S` is skills, `E` experience, `C` education, `T` TF-IDF similarity and `R` the relevance factor. If the job names technical skills and none match, the score is capped at 44.

## Quick start

Requires Python 3.10 or newer.

```bash
git clone https://github.com/shivambhasin21/resumerank.git
cd resumerank
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000 and use **Sign up** to create an account. The SQLite database and a random secret key are created on first run.

## Configuration

| Variable | Purpose |
|---|---|
| `FLASK_SECRET_KEY` | Session signing key. Set it in production. If unset, a random key is created once and kept in `.secret_key`. |
| `APP_USERNAME`, `APP_PASSWORD` | Optional built-in admin account. It exists only when `APP_PASSWORD` is set; there is no default password. |

## Tests

```bash
pip install pytest
python -m pytest test_resume_tiers.py
python test_ai.py
```

## Project structure

- `app.py`: Flask app, authentication, parsing and scoring
- `templates/`: Jinja2 pages (landing, roles, results, dashboard, history, candidate detail)
- `static/`: styles and scripts
- `render.yaml`, `Procfile`: deployment settings for Render (gunicorn)
- `SYNOPSIS.md`, `VIVA_NOTES.md`: project documentation

## Limitations

Skills come from a fixed list, TF-IDF compares shared words rather than meaning, scanned (image-only) resumes cannot be read, and the evaluation used a small set of sample resumes. It is a screening aid, not a replacement for a recruiter's judgment.
