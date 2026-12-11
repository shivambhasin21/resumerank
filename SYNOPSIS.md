# Project Synopsis — AI-Based Resume Screening System

Abstract
--------
This project implements a prototype recruiter tool that automates preliminary resume screening. It combines TF-IDF text similarity with a simple skill-keyword heuristic to produce ranked candidate lists for given job descriptions. The application stores screenings in SQLite and exposes a recruiter-friendly dashboard.

Motivation
----------
Manual resume shortlisting is time-consuming and subjective. This system provides a reproducible, explainable starting point that shortlists candidates using textual similarity and explicit skill matches.

Objectives
----------
- Design and implement a web-based prototype for resume screening.
- Support PDF and DOCX resume formats with text extraction.
- Rank candidates using TF-IDF similarity plus skill heuristics.
- Persist results and provide a dashboard for recruiter workflows.

Methodology
-----------
- Resume parsing: `PyPDF2` for PDF, `python-docx` for DOCX, and fallback to plain text.
- Feature extraction: `TfidfVectorizer` (scikit-learn) on job description and resume text.
- Scoring: weighted combination of TF-IDF cosine similarity (60%) and matched skills ratio (40%), with optional experience bonus.
- Persistence: SQLite database storing jobs and screenings.
- Web UI: `Flask` for routes and templates; session-based login for recruiter access.

Tools & Libraries
-----------------
- Python 3.12
- Flask
- scikit-learn
- PyPDF2
- python-docx
- SQLite (built-in)

Expected Outcomes
-----------------
- A working prototype demonstrating automated shortlisting and a basic recruiter dashboard.
- Project artifacts: source code, README, synopsis, and demo instructions.

Project Timeline (suggested)
----------------------------
- Week 1: Requirements, design, and environment setup
- Week 2: Resume parsing and scoring prototype
- Week 3: UI, database persistence, and routing
- Week 4: Testing, polish, and documentation

Conclusion
----------
This prototype provides an extensible foundation for a final-year project. Future work could add model-based resume understanding, richer candidate profiles, and deployment.
