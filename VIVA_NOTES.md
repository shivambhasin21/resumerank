# Viva / Demo Notes — AI Resume Screening

Demo flow
---------
1. Start the app and open `http://127.0.0.1:5000`.
2. Log in using admin / admin123.
3. Create a job under `Jobs` or paste a job description on the home page.
4. Upload one or multiple resumes (use `sample2.txt` for quick testing).
5. Review the `Results` and click a candidate to see details and matched keywords.

Key technical points to explain
-------------------------------
- Text extraction: PDFs via `PyPDF2`, DOCX via `python-docx`.
- Scoring formula: 0.6 * TF-IDF similarity + 0.4 * skill-match ratio. Values normalized to 0–100.
- Experience bonus: +10 applied heuristically when both job and resume mention experience-related phrases.
- Persistence: SQLite `jobs` and `screenings` tables allow history and repeatability.

Potential viva questions & short answers
--------------------------------------
- Q: Why TF-IDF? — A: It's lightweight, explainable, and effective for keyword relevance without training data.
- Q: How to reduce false positives? — A: Combine with resume structure parsing, named-entity recognition, or a trained classifier.
- Q: Can this be biased? — A: Yes; the heuristic favors keyword overlap. Mitigate by anonymizing resumes and tuning thresholds.
- Q: Next improvements? — A: Add transformer-based semantic encoding, richer feature extraction, and user feedback loop.

Troubleshooting
---------------
- If the app doesn't start, ensure dependencies are installed in the virtual environment and run `app.py` with the venv Python.
