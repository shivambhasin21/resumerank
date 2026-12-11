from flask import Flask, abort, render_template, request, redirect, url_for, session
from functools import wraps
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
try:
    from pypdf import PdfReader
except ImportError:  # fall back to the old library if pypdf is not installed yet
    from PyPDF2 import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from docx import Document
import os
import re
import secrets
import hmac
import sqlite3
import uuid
import time
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime, timedelta

app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_secret_key():
    """Use FLASK_SECRET_KEY if set, otherwise create a random key once and keep it in .secret_key."""
    env_key = os.environ.get('FLASK_SECRET_KEY')
    if env_key:
        return env_key
    key_path = os.path.join(BASE_DIR, '.secret_key')
    try:
        with open(key_path, 'r', encoding='utf-8') as f:
            saved = f.read().strip()
        if saved:
            return saved
    except OSError:
        pass
    new_key = secrets.token_hex(32)
    try:
        with open(key_path, 'w', encoding='utf-8') as f:
            f.write(new_key)
    except OSError:
        pass
    return new_key


app.secret_key = load_secret_key()
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=8)
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', '0').lower() in {'1', 'true', 'yes'}
DB_NAME = os.path.join(BASE_DIR, 'resume_screening.db')
DEFAULT_USERNAME = os.environ.get('APP_USERNAME', 'admin')
# The built-in admin account only exists when APP_PASSWORD is set; there is no default password.
DEFAULT_PASSWORD = os.environ.get('APP_PASSWORD', '')
ADMIN_ENABLED = bool(DEFAULT_PASSWORD)
ALLOWED_EXTENSIONS = {'.txt', '.pdf', '.docx'}
FLASK_DEBUG = os.environ.get('FLASK_DEBUG', '0').lower() in {'1', 'true', 'yes'}

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


@app.context_processor
def inject_csrf_token():
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_urlsafe(32)
    return {'csrf_token': session['_csrf_token']}


@app.before_request
def validate_csrf_token():
    if request.method == 'POST':
        submitted_token = request.form.get('csrf_token', '')
        session_token = session.get('_csrf_token', '')
        if not session_token or not hmac.compare_digest(submitted_token, session_token):
            return render_template('error.html', heading='Your session expired',
                                   message='Reload the page and try again.', action='Back to the home page'), 400


security_handler = RotatingFileHandler(os.path.join(BASE_DIR, 'security.log'), maxBytes=512 * 1024, backupCount=2, encoding='utf-8')
security_handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
security_log = logging.getLogger('resumerank.security')
security_log.setLevel(logging.INFO)
security_log.addHandler(security_handler)


@app.after_request
def add_security_headers(response):
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src https://fonts.gstatic.com; img-src 'self' data:; frame-ancestors 'none'; "
        "form-action 'self'; base-uri 'self'; object-src 'none'"
    )
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
    if app.config['SESSION_COOKIE_SECURE']:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    if not request.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'no-store'
    return response


# Simple in-memory throttle for sign-in and sign-up attempts (resets when the server restarts).
ATTEMPTS = {}
LOGIN_LIMIT, LOGIN_WINDOW = 5, 15 * 60
SIGNUP_LIMIT, SIGNUP_WINDOW = 10, 60 * 60


def recent_attempts(key, window):
    now = time.time()
    ATTEMPTS[key] = [t for t in ATTEMPTS.get(key, []) if now - t < window]
    return ATTEMPTS[key]


def record_attempt(key):
    ATTEMPTS.setdefault(key, []).append(time.time())


def current_owner():
    return session.get('username')


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS screenings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER,
            job_description TEXT NOT NULL,
            candidate_name TEXT NOT NULL,
            score INTEGER NOT NULL,
            status TEXT NOT NULL,
            matches TEXT,
            keywords TEXT,
            suggestion TEXT,
            created_at TEXT NOT NULL,
            owner TEXT
        )
    ''')

    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    ''')

    existing_columns = [row[1] for row in conn.execute('PRAGMA table_info(screenings)').fetchall()]
    missing_columns = [
        ('job_id', 'ALTER TABLE screenings ADD COLUMN job_id INTEGER'),
        ('job_description', 'ALTER TABLE screenings ADD COLUMN job_description TEXT'),
        ('candidate_name', 'ALTER TABLE screenings ADD COLUMN candidate_name TEXT'),
        ('score', 'ALTER TABLE screenings ADD COLUMN score INTEGER'),
        ('status', 'ALTER TABLE screenings ADD COLUMN status TEXT'),
        ('matches', 'ALTER TABLE screenings ADD COLUMN matches TEXT'),
        ('keywords', 'ALTER TABLE screenings ADD COLUMN keywords TEXT'),
        ('suggestion', 'ALTER TABLE screenings ADD COLUMN suggestion TEXT'),
        ('created_at', 'ALTER TABLE screenings ADD COLUMN created_at TEXT'),
        ('owner', 'ALTER TABLE screenings ADD COLUMN owner TEXT'),
    ]

    for column_name, alter_sql in missing_columns:
        if column_name not in existing_columns:
            conn.execute(alter_sql)

    # Normalize records created before the four-tier status model was introduced.
    conn.execute('''
        UPDATE screenings
        SET score = COALESCE(score, 0),
            status = CASE
                WHEN COALESCE(score, 0) >= 80 THEN 'Excellent Fit'
                WHEN COALESCE(score, 0) >= 65 THEN 'Good Fit'
                WHEN COALESCE(score, 0) >= 45 THEN 'Borderline'
                ELSE 'Reject'
            END
        WHERE status IS NULL
           OR status NOT IN ('Excellent Fit', 'Good Fit', 'Borderline', 'Reject')
    ''')

    # Results saved before accounts owned their data belong to the built-in admin name.
    conn.execute('UPDATE screenings SET owner = ? WHERE owner IS NULL', (DEFAULT_USERNAME,))
    conn.commit()
    conn.close()


def seed_demo_data():
    conn = get_db_connection()
    existing_jobs = conn.execute('SELECT COUNT(*) AS count FROM jobs').fetchone()['count']
    if existing_jobs == 0:
        demo_jobs = [
            ('Python Developer', 'We are hiring a Python Developer to build backend services, write clean APIs, and work with databases and automation tools. Must have experience in Python, Flask, SQL, Git, and problem solving. Strong communication and teamwork skills required.'),
            ('Web Developer', 'We are looking for a Web Developer with strong front-end and back-end skills. Candidate should be comfortable with HTML, CSS, JavaScript, React, Node.js, and REST APIs. Must also understand responsive design, testing, and deployment workflows.'),
            ('Data Analyst', 'We are hiring a Data Analyst to collect, clean, and interpret business data. Candidate should have experience with Excel, SQL, Python, dashboards, and data visualization. Strong analytical thinking and reporting skills are important.'),
            ('Software Engineer', 'We are looking for a Software Engineer to design, develop, and maintain enterprise software. Must have experience in software design, Python or JavaScript, databases, debugging, testing, and working in agile teams.'),
        ]
        conn.executemany(
            'INSERT INTO jobs (title, description, created_at) VALUES (?, ?, ?)',
            [(title, description, datetime.now().strftime('%Y-%m-%d %H:%M:%S')) for title, description in demo_jobs]
        )
    conn.commit()
    conn.close()


init_db()
seed_demo_data()

STOP_WORDS = {
    'the', 'and', 'for', 'with', 'this', 'that', 'from', 'into', 'your', 'have',
    'been', 'will', 'about', 'their', 'them', 'they', 'themself', 'what', 'which',
    'where', 'when', 'while', 'through', 'using', 'used', 'also', 'should', 'would',
    'could', 'here', 'there', 'after', 'before', 'during', 'without', 'within', 'under',
    'over', 'upon', 'among', 'between', 'into', 'like', 'more', 'most', 'some', 'such',
    'than', 'then', 'very', 'make', 'need', 'work', 'works', 'team', 'projects', 'project'
}

SKILL_KEYWORDS = [
    # Programming and tools
    'python', 'java', 'javascript', 'sql', 'mysql', 'mongodb', 'html', 'css', 'flask', 'django', 'react', 'node', 'express', 'csharp', 'c++', 'machine learning', 'artificial intelligence', 'nlp', 'data science', 'deep learning', 'spark', 'pandas', 'numpy', 'tensorflow', 'pytorch', 'aws', 'azure', 'docker', 'kubernetes', 'git', 'linux', 'testing', 'ui', 'ux', 'figma',
    # Web and software development
    'typescript', 'angular', 'vue', 'php', 'golang', 'kotlin', 'swift', 'android', 'ios', 'rest api', 'graphql', 'postgresql', 'redis', 'ci/cd', 'jenkins', 'terraform', 'devops', 'microservices', 'selenium',
    # Analytics, business, finance, sales, security, policy (from previous list)
    'excel', 'power bi', 'tableau', 'data analysis', 'data visualization', 'dashboards', 'reporting', 'statistics', 'business analysis', 'requirements gathering', 'jira', 'agile', 'project management', 'financial analysis', 'risk assessment', 'credit risk', 'kyc', 'aml', 'compliance', 'lending', 'crm', 'sales', 'negotiation', 'marketing', 'seo', 'google analytics', 'communication', 'presentation', 'cybersecurity', 'siem', 'networking', 'vulnerability assessment', 'policy analysis', 'research', 'public relations', 'media relations', 'stakeholder management',
    # Data and AI
    'etl', 'data warehousing', 'hadoop', 'scikit-learn', 'nltk', 'opencv', 'computer vision', 'data mining',
    # Finance and accounting
    'accounting', 'auditing', 'budgeting', 'forecasting', 'taxation', 'tally',
    # Operations and people
    'recruitment', 'payroll', 'supply chain', 'logistics', 'customer service', 'team leadership', 'problem solving',
    # Design and content
    'photoshop', 'illustrator', 'content writing', 'social media', 'copywriting'
]

POPULAR_JOB_OPTIONS = {
    'Python Developer': '''We are hiring a Python Developer to build backend services, write clean APIs, and work with databases and automation tools. Must have experience in Python, Flask, SQL, Git, and problem solving. Strong communication and teamwork skills required.''',
    'Web Developer': '''We are looking for a Web Developer with strong front-end and back-end skills. Candidate should be comfortable with HTML, CSS, JavaScript, React, Node.js, and REST APIs. Must also understand responsive design, testing, and deployment workflows.''',
    'Data Analyst': '''We are hiring a Data Analyst to collect, clean, and interpret business data. Candidate should have experience with Excel, SQL, Python, dashboards, and data visualization. Strong analytical thinking and reporting skills are important.''',
    'Software Engineer': '''We are looking for a Software Engineer to design, develop, and maintain enterprise software. Must have experience in software design, Python or JavaScript, databases, debugging, testing, and working in agile teams.''',
}

INDUSTRY_ROLES = {
    'Banking': [
        {'title': 'Banking Analyst', 'description': 'Analyze financial statements, banking products, customer trends, and market data. Prepare reports that support lending, investment, and risk decisions. Strong Excel, SQL, financial analysis, and communication skills are preferred.'},
        {'title': 'Credit Risk Analyst', 'description': 'Evaluate borrower applications, credit histories, financial statements, and repayment risks. Build risk reports and recommend approval limits while following banking regulations and internal policies.'},
        {'title': 'Relationship Manager', 'description': 'Manage customer relationships, understand banking needs, recommend suitable financial products, and maintain compliance with KYC, AML, and service-quality requirements.'},
    ],
    'IT': [
        {'title': 'Python Developer', 'description': 'Build and maintain backend services, REST APIs, automation tools, and database integrations using Python, Flask or Django, SQL, Git, testing, and deployment practices.'},
        {'title': 'Data Analyst', 'description': 'Collect, clean, analyze, and visualize business data. Create dashboards and reports using SQL, Python, Excel, Power BI, or Tableau to support measurable business decisions.'},
        {'title': 'Cybersecurity Analyst', 'description': 'Monitor security events, investigate incidents, assess vulnerabilities, and improve organizational defenses. Knowledge of networking, Linux, SIEM tools, risk assessment, and security standards is useful.'},
    ],
    'Commerce': [
        {'title': 'Business Analyst', 'description': 'Gather business requirements, study processes, define measurable improvements, and coordinate between stakeholders and technical teams. Strong analytical, documentation, and communication skills are required.'},
        {'title': 'E-commerce Manager', 'description': 'Manage online sales channels, product listings, customer journeys, digital campaigns, and conversion performance. Experience with analytics, marketplaces, CRM, and digital marketing is preferred.'},
        {'title': 'Sales Executive', 'description': 'Develop customer relationships, identify sales opportunities, present products, achieve revenue targets, and maintain accurate CRM records. Strong negotiation and communication skills are essential.'},
    ],
    'Politics and Public Policy': [
        {'title': 'Policy Analyst', 'description': 'Research legislation, public programs, social trends, and economic data. Prepare evidence-based policy briefs and recommendations for public institutions, think tanks, or advisory organizations.'},
        {'title': 'Political Researcher', 'description': 'Conduct research on public opinion, electoral issues, political developments, and constituency trends. Analyze qualitative and quantitative information and communicate findings clearly.'},
        {'title': 'Public Relations Officer', 'description': 'Develop public communication plans, prepare press materials, coordinate media interactions, and manage stakeholder messaging while maintaining accuracy, transparency, and professional standards.'},
    ],
}


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('landing'))
        return f(*args, **kwargs)
    return decorated_function


def extract_text_from_file(file_path):
    if file_path.lower().endswith('.pdf'):
        try:
            reader = PdfReader(file_path)
            pages = []
            for page in reader.pages:
                pages.append(page.extract_text() or '')
            return '\n'.join(pages)
        except Exception:
            return ''

    if file_path.lower().endswith('.docx'):
        try:
            doc = Document(file_path)
            return '\n'.join(paragraph.text for paragraph in doc.paragraphs)
        except Exception:
            return ''

    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read()
    except Exception:
        try:
            with open(file_path, 'r', encoding='latin-1', errors='ignore') as f:
                return f.read()
        except Exception:
            return ''


def preprocess_text(text):
    text = text.lower()
    text = re.sub(r'[^a-z0-9\s]', ' ', text)
    tokens = text.split()
    tokens = [t for t in tokens if len(t) > 2 and t not in STOP_WORDS]
    return tokens


def get_top_keywords(text, limit=12):
    tokens = preprocess_text(text)
    freq = {}
    for token in tokens:
        freq[token] = freq.get(token, 0) + 1
    sorted_keywords = sorted(freq.items(), key=lambda item: (-item[1], item[0]))
    return [keyword for keyword, _ in sorted_keywords[:limit]]


def contains_term(text, term):
    return re.search(rf'(?<!\w){re.escape(term)}(?!\w)', text, re.IGNORECASE) is not None


# Alternative spellings people use for the same skill.
SKILL_ALIASES = {
    'csharp': ['c#', 'c sharp'],
    'javascript': ['js'],
    'node': ['nodejs', 'node.js'],
    'react': ['reactjs', 'react.js'],
    'vue': ['vuejs', 'vue.js'],
    'angular': ['angularjs'],
    'postgresql': ['postgres'],
    'mongodb': ['mongo'],
    'machine learning': ['ml'],
    'artificial intelligence': ['ai'],
    'nlp': ['natural language processing'],
    'kubernetes': ['k8s'],
    'power bi': ['powerbi'],
    'ci/cd': ['ci cd', 'cicd'],
    'rest api': ['restful api', 'restful'],
    'aws': ['amazon web services'],
    'ui': ['user interface'],
    'ux': ['user experience'],
    'data visualization': ['data visualisation'],
    'google analytics': ['ga4'],
    'scikit-learn': ['sklearn'],
    'golang': ['go lang'],
    'kyc': ['know your customer'],
    'aml': ['anti money laundering'],
    'crm': ['customer relationship management'],
    'seo': ['search engine optimization'],
    'agile': ['scrum'],
    'dashboards': ['dashboard'],
    'microservices': ['microservice'],
    'statistics': ['statistic'],
}


# Soft skills are shown as matched/missing but do not drive the score when the job names technical skills.
SOFT_SKILLS = {'communication', 'presentation', 'problem solving', 'team leadership', 'negotiation',
               'stakeholder management', 'customer service'}


def term_pattern(term):
    """Whole-word pattern that tolerates plurals (dashboard/dashboards) and space-or-hyphen spelling."""
    parts = re.split(r'[\s\-]+', term.lower())
    body = r'[\s\-]+'.join(re.escape(p) for p in parts)
    return rf'(?<!\w){body}(?:s|es)?(?!\w)'


def skill_present(text, skill):
    variants = [skill] + SKILL_ALIASES.get(skill, [])
    return any(re.search(term_pattern(v), text, re.IGNORECASE) for v in variants)


YEARS_PATTERN = re.compile(r'(\d{1,2}(?:\.\d)?)\s*(?:\+|plus)?\s*(?:-|to)?\s*(?:\d{1,2}\s*)?(?:years?|yrs?)\b(?!\s*old)')


def extract_years(text):
    """Return every 'N years' figure written in the text (e.g. '5 years', '3+ yrs', '2-4 years' counts as 2)."""
    found = []
    for match in YEARS_PATTERN.finditer(text.lower()):
        value = float(match.group(1))
        if 0 < value <= 40:
            found.append(value)
    return found


def has_word(text, words):
    return any(re.search(term_pattern(w), text, re.IGNORECASE) for w in words)


def normalize_token(token):
    if len(token) > 3 and token.endswith('s') and not token.endswith('ss'):
        return token[:-1]
    return token


def get_missing_skills(job_description, resume_text, limit=10):
    job_lower = job_description.lower()
    resume_lower = resume_text.lower()
    return [skill for skill in SKILL_KEYWORDS
            if skill_present(job_lower, skill) and not skill_present(resume_lower, skill)][:limit]


def get_job_keywords_in_resume(job_description, resume_text, limit=12):
    """Words the job description asks for that also appear in the resume, most-repeated first."""
    job_tokens = [t for t in preprocess_text(job_description) if not t.isdigit()]
    resume_words = {normalize_token(t) for t in preprocess_text(resume_text)}
    freq = {}
    for token in job_tokens:
        freq[token] = freq.get(token, 0) + 1
    matched = [t for t in freq if normalize_token(t) in resume_words]
    matched.sort(key=lambda t: (-freq[t], t))
    return matched[:limit]


# Fit bands, highest first: (minimum score, status name, plain-language meaning)
FIT_BANDS = [
    (80, 'Excellent Fit', 'Matches the required skills closely. Shortlist and interview.'),
    (65, 'Good Fit', 'Matches most required skills. Worth a closer look.'),
    (45, 'Borderline', 'Matches some required skills. Review manually.'),
    (0, 'Reject', 'Matches few or none of the required skills.'),
]

SCORE_WEIGHTS = [
    ('Skills', 40, 'Share of the job\'s required skills that appear in the resume.'),
    ('Experience', 30, 'Projects, internships and work descriptions found in the resume.'),
    ('Education', 20, 'Degrees, diplomas and certifications found in the resume.'),
    ('Semantic match', 10, 'How similar the resume\'s wording is to the job description overall.'),
]


def get_status_from_score(score):
    for minimum, name, _ in FIT_BANDS:
        if score >= minimum:
            return name
    return FIT_BANDS[-1][1]


def fit_band_ranges():
    rows, upper = [], 100
    for minimum, name, meaning in FIT_BANDS:
        rows.append({'name': name, 'low': minimum, 'high': upper, 'meaning': meaning,
                     'css': name.lower().replace(' ', '-')})
        upper = minimum - 1
    return rows


def build_improvement_suggestion(job_description, resume_text, score, ai_scores):
    job_lower = (job_description or '').lower()
    resume_lower = (resume_text or '').lower()
    weak_areas = []

    if ai_scores.get('skill', 0) < 60:
        weak_areas.append('skills')
    if ai_scores.get('experience', 0) < 60:
        weak_areas.append('experience')
    if ai_scores.get('cert', 0) < 60:
        weak_areas.append('education or certifications')
    if ai_scores.get('semantic', 0) < 60:
        weak_areas.append('alignment to the role')

    if not weak_areas:
        return (
            'This resume is already well aligned with the role. Keep strengthening it by adding measurable project outcomes, '
            'quantified impact, and any recent certifications or leadership work to stay competitive.'
        )

    area_text = ', '.join(weak_areas)
    improvement_parts = []

    if 'skills' in weak_areas:
        improvement_parts.append('adding the relevant technical skills mentioned in the job description, especially Python, SQL, APIs, testing, and domain tools')
    if 'experience' in weak_areas:
        improvement_parts.append('highlighting project experience with clear responsibilities, tools used, and measurable achievements')
    if 'education or certifications' in weak_areas:
        improvement_parts.append('including certifications, coursework, training, degree details, and any relevant professional learning')
    if 'alignment to the role' in weak_areas:
        improvement_parts.append('rewriting the summary and bullet points to match the job requirements more closely and emphasize skills directly relevant to the role')

    improvement_text = '; '.join(improvement_parts)
    return (
        f'This resume is currently rated as {get_status_from_score(score)}. To improve, focus on {area_text}. '
        f'It can be improved by {improvement_text}. Keep the wording action-oriented and show measurable impact so recruiters can see direct fit with the job.'
    )


def calculate_resume_score(job_description, resume_text):
    """
    Advanced AI-based resume screening using machine learning and NLP.
    Evaluates resume against job requirements using:
    - TF-IDF vectorization for semantic similarity
    - Skill matching and keyword analysis
    - Pattern recognition for experience extraction
    - Multi-weighted scoring model
    """
    job_lower = job_description.lower()
    resume_lower = resume_text.lower()
    job_tokens = preprocess_text(job_description)
    resume_tokens = preprocess_text(resume_text)

    if not job_tokens or not resume_tokens:
        return 0, [], [], {'skill': 0, 'experience': 0, 'cert': 0, 'semantic': 0}

    # 1. AI-BASED SKILLS SCORING (40%) - Keyword matching
    job_skill_matches = [skill for skill in SKILL_KEYWORDS if skill_present(job_lower, skill)]
    resume_skill_matches = [skill for skill in job_skill_matches if skill_present(resume_lower, skill)]

    scoring_skills = [skill for skill in job_skill_matches if skill not in SOFT_SKILLS] or job_skill_matches
    scored_matches = [skill for skill in scoring_skills if skill in resume_skill_matches]

    if scoring_skills:
        skill_score = (len(scored_matches) / len(scoring_skills)) * 100
    else:
        # No known skills named in the job: score by how many of its distinctive words the resume covers.
        job_words = {normalize_token(t) for t in job_tokens if not t.isdigit()}
        resume_words = {normalize_token(t) for t in resume_tokens}
        coverage = len(job_words & resume_words) / len(job_words) if job_words else 0
        skill_score = min(100, coverage * 200)

    # 2. AI-BASED EXPERIENCE SCORING (30%) - Pattern extraction using regex
    experience_keywords = ['project', 'experience', 'worked', 'developed', 'built', 'created', 'implemented', 'internship', 'intern', 'freelance', 'responsible', 'contributed', 'designed']
    job_exp_keywords = [kw for kw in experience_keywords if has_word(job_lower, [kw])]
    resume_exp_keywords = [kw for kw in experience_keywords if has_word(resume_lower, [kw])]
    
    # AI Pattern Recognition - Extract contextual work descriptions
    project_patterns = re.findall(r'\b(?:projects?|developed|built|created|implemented)\b[:\s]+([^.\n]{10,100})', resume_lower)
    internship_patterns = re.findall(r'\b(?:internship|intern|co-op)\b[:\s]+([^.\n]{10,100})', resume_lower)
    work_patterns = re.findall(r'\b(?:worked|responsible for|contributed to)\b[:\s]+([^.\n]{10,100})', resume_lower)
    
    has_relevant_experience = len(resume_exp_keywords) > 0
    has_project_description = len(project_patterns) > 0
    has_internship = len(internship_patterns) > 0
    has_work_description = len(work_patterns) > 0
    
    experience_score = 0
    if has_relevant_experience:
        experience_score += 25
    if has_project_description:
        experience_score += 25
    if has_internship:
        experience_score += 20
    if has_work_description:
        experience_score += 15
    
    # Years of experience: compare what the resume states with what the job asks for.
    resume_years = max(extract_years(resume_lower), default=0)
    required_years = min(extract_years(job_lower), default=0)
    if resume_years:
        if required_years:
            experience_score += round(40 * min(1, resume_years / required_years))
        else:
            experience_score += min(40, round(resume_years * 8))
    elif required_years:
        experience_score = max(0, experience_score - 10)

    # AI Deduction Logic - Penalty if requirements not met
    if 'experience' in job_lower and 'experience' not in resume_lower and not resume_years:
        experience_score = max(0, experience_score - 20)
    
    experience_score = min(experience_score, 100)

    # 3. AI-BASED EDUCATION & CERTIFICATION SCORING (20%)
    cert_keywords = ['certificate', 'certification', 'certified', 'degree', 'diploma', 'award', 'achievement', 'course', 'training', 'bootcamp', 'b.tech', 'm.tech', 'b.e', 'b.s', 'b.sc', 'm.sc', 'bsc', 'msc', 'bachelor', 'master', 'mca', 'mba', 'phd', 'doctorate']
    cert_patterns = re.findall(r'(?:certificate|certification|certified|degree|diploma|award|course)[:\s]+([^.\n]{5,60})', resume_lower)
    
    has_cert = has_word(resume_lower, cert_keywords)
    cert_score = 0
    if has_cert:
        cert_score = 50
    if len(cert_patterns) >= 2:
        cert_score = min(cert_score + 30, 100)
    elif len(cert_patterns) == 1:
        cert_score = min(cert_score + 15, 100)

    # 4. SEMANTIC SIMILARITY SCORING (10%) - AI NLP using TF-IDF & Cosine Similarity
    # This uses machine learning to understand semantic meaning beyond keywords
    vectorizer = TfidfVectorizer(
        stop_words='english', 
        ngram_range=(1, 3),  # Analyze 1, 2, and 3-word phrases
        max_features=100,
        sublinear_tf=True  # Apply sublinear term frequency scaling
    )
    try:
        tfidf_matrix = vectorizer.fit_transform([job_description, resume_text])
        semantic_similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0] * 100
    except ValueError:
        semantic_similarity = 50

    # WEIGHTED FINAL SCORE - AI Decision Making
    # Experience and education are only evidence of fit when the resume actually matches the job,
    # so they count in proportion to skill relevance (full credit once every required skill matches).
    relevance = 0.35 + 0.65 * (skill_score / 100)
    final_score = round(
        (skill_score * 0.40) +
        ((experience_score * 0.30) + (cert_score * 0.20)) * relevance +
        (semantic_similarity * 0.10)
    )
    
    final_score = min(max(final_score, 0), 100)

    # Guard: if the job names specific skills and the resume has none of them, never rate above Reject.
    if scoring_skills and not scored_matches:
        final_score = min(final_score, 44)

    # Extract AI analysis components
    matched_skills = resume_skill_matches[:10]
    relevant_keywords = sorted(set(job_tokens).intersection(set(resume_tokens)))[:10]
    
    # AI Scoring breakdown for explanation
    ai_scores = {
        'skill': round(skill_score),
        'experience': round(experience_score),
        'cert': round(cert_score),
        'semantic': round(semantic_similarity)
    }

    return final_score, matched_skills, relevant_keywords, ai_scores




def get_jobs():
    conn = get_db_connection()
    jobs = conn.execute('SELECT * FROM jobs ORDER BY id DESC').fetchall()
    conn.close()
    return jobs


def get_recent():
    conn = get_db_connection()
    recent = conn.execute('SELECT * FROM screenings WHERE owner = ? ORDER BY id DESC LIMIT 8', (current_owner(),)).fetchall()
    conn.close()
    return recent


def get_summary():
    conn = get_db_connection()
    owner = (current_owner(),)
    total = conn.execute('SELECT COUNT(*) AS count FROM screenings WHERE owner = ?', owner).fetchone()['count']
    excellent_fit = conn.execute("SELECT COUNT(*) AS count FROM screenings WHERE owner = ? AND status = 'Excellent Fit'", owner).fetchone()['count']
    good_fit = conn.execute("SELECT COUNT(*) AS count FROM screenings WHERE owner = ? AND status = 'Good Fit'", owner).fetchone()['count']
    borderline = conn.execute("SELECT COUNT(*) AS count FROM screenings WHERE owner = ? AND status = 'Borderline'", owner).fetchone()['count']
    reject = conn.execute("SELECT COUNT(*) AS count FROM screenings WHERE owner = ? AND status = 'Reject'", owner).fetchone()['count']
    conn.close()
    return {
        'total': total,
        'excellent_fit': excellent_fit,
        'good_fit': good_fit,
        'borderline': borderline,
        'reject': reject,
    }


def save_screening_results(job_id, job_description, results):
    conn = get_db_connection()
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    for result in results:
        conn.execute(
            'INSERT INTO screenings (job_id, job_description, candidate_name, score, status, matches, keywords, suggestion, created_at, owner) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                job_id,
                job_description,
                result['name'],
                result['score'],
                result['status'],
                ', '.join(result['matches']),
                ', '.join(result['keywords']),
                result.get('suggestion', ''),
                timestamp,
                current_owner(),
            )
        )
    conn.commit()
    conn.close()


@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404


@app.errorhandler(405)
def method_not_allowed(error):
    return render_template('error.html', heading="That action isn't available here",
                           message='Use the buttons and links inside the app instead.'), 405


@app.errorhandler(413)
def too_large(error):
    return render_template('error.html', heading='Upload too large',
                           message='Each upload can be up to 16 MB in total. Try fewer or smaller resumes.',
                           action='Back to the home page'), 413


@app.route('/welcome', methods=['GET'])
def landing():
    if session.get('logged_in'):
        return redirect(url_for('roles'))
    return render_template('landing.html')


DUMMY_HASH = generate_password_hash('not-a-real-password')


def start_session(username):
    session.clear()
    session['logged_in'] = True
    session['username'] = username
    session.permanent = True


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        key = ('login', request.remote_addr, username.lower())
        if len(recent_attempts(key, LOGIN_WINDOW)) >= LOGIN_LIMIT:
            security_log.warning('login locked ip=%s user=%r', request.remote_addr, username[:40])
            return render_template('login.html', error='Too many failed attempts. Try again in 15 minutes.'), 429
        if ADMIN_ENABLED and hmac.compare_digest(username.encode(), DEFAULT_USERNAME.encode()) \
                and hmac.compare_digest(password.encode(), DEFAULT_PASSWORD.encode()):
            start_session(username)
            security_log.info('login ok (admin) ip=%s', request.remote_addr)
            return redirect(url_for('roles'))
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        # Always run a hash check so unknown usernames take as long as wrong passwords.
        password_ok = check_password_hash(user['password_hash'] if user else DUMMY_HASH, password)
        if user and password_ok:
            start_session(user['username'])
            ATTEMPTS.pop(key, None)
            security_log.info('login ok user=%r ip=%s', user['username'], request.remote_addr)
            return redirect(url_for('roles'))
        record_attempt(key)
        security_log.warning('login failed ip=%s user=%r', request.remote_addr, username[:40])
        return render_template('login.html', error='Invalid username or password.'), 401
    return render_template('login.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        error = None
        signup_key = ('signup', request.remote_addr)
        if len(recent_attempts(signup_key, SIGNUP_WINDOW)) >= SIGNUP_LIMIT:
            security_log.warning('signup throttled ip=%s', request.remote_addr)
            return render_template('signup.html', error='Too many sign-ups from this device. Try again later.'), 429
        record_attempt(signup_key)
        if not re.fullmatch(r'[A-Za-z0-9_.-]{3,30}', username):
            error = 'Username must be 3-30 characters (letters, numbers, _ . -).'
        elif len(password) < 8:
            error = 'Password must be at least 8 characters.'
        elif len(password) > 128:
            error = 'Password must be 128 characters or fewer.'
        elif password != confirm:
            error = 'Passwords do not match.'
        elif username.lower() == DEFAULT_USERNAME.lower():
            error = 'That username is already taken.'
        if error:
            return render_template('signup.html', error=error)
        conn = get_db_connection()
        if conn.execute('SELECT 1 FROM users WHERE lower(username) = lower(?)', (username,)).fetchone():
            conn.close()
            return render_template('signup.html', error='That username is already taken.')
        try:
            conn.execute(
                'INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)',
                (username, generate_password_hash(password), datetime.now().isoformat()),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            return render_template('signup.html', error='That username is already taken.')
        finally:
            conn.close()
        start_session(username)
        security_log.info('signup ok user=%r ip=%s', username, request.remote_addr)
        return redirect(url_for('roles'))
    return render_template('signup.html')


@app.route('/logout', methods=['POST'])
@login_required
def logout():
    session.clear()
    return redirect(url_for('landing'))


@app.route('/', methods=['GET'])
def home():
    return redirect(url_for('roles'))


@app.route('/screen', methods=['GET'])
@login_required
def index():
    jobs = get_jobs()
    recent = get_recent()
    summary = get_summary()
    return render_template('index.html', jobs=jobs, recent=recent, summary=summary, popular_jobs=POPULAR_JOB_OPTIONS)


@app.route('/dashboard', methods=['GET'])
@login_required
def dashboard():
    summary = get_summary()
    recent = get_recent()
    conn = get_db_connection()
    avg_row = conn.execute('SELECT AVG(score) AS avg FROM screenings WHERE owner = ?', (current_owner(),)).fetchone()
    top = conn.execute('SELECT * FROM screenings WHERE owner = ? ORDER BY score DESC, id DESC LIMIT 5', (current_owner(),)).fetchall()
    conn.close()
    average_score = round(avg_row['avg']) if avg_row['avg'] is not None else None

    segments = [
        ('Excellent fit', summary['excellent_fit'], '#22a35a'),
        ('Good fit', summary['good_fit'], '#3b82f6'),
        ('Borderline', summary['borderline'], '#f4b73f'),
        ('Reject', summary['reject'], '#e0505f'),
    ]
    total = summary['total']
    stops, start, fit_rows = [], 0.0, []
    for label, count, color in segments:
        pct = (count / total * 100) if total else 0
        if count:
            stops.append(f'{color} {start:.2f}% {start + pct:.2f}%')
        start += pct
        fit_rows.append({'label': label, 'count': count, 'pct': round(pct), 'color': color})
    donut = f"conic-gradient({', '.join(stops)})" if stops else 'conic-gradient(#e8ece8 0 100%)'

    return render_template('dashboard.html', summary=summary, recent=recent, top=top,
                           average_score=average_score, fit_rows=fit_rows, donut=donut)


@app.route('/scoring', methods=['GET'])
@login_required
def scoring():
    return render_template('scoring.html', bands=fit_band_ranges(), weights=SCORE_WEIGHTS,
                           soft_skills=sorted(SOFT_SKILLS), skill_count=len(SKILL_KEYWORDS))


@app.route('/roles', methods=['GET'])
@login_required
def roles():
    return render_template('roles.html', industries=INDUSTRY_ROLES)


@app.route('/jobs', methods=['GET'])
@login_required
def jobs():
    return redirect(url_for('index'))


@app.route('/candidate/<int:screening_id>', methods=['GET'])
@login_required
def candidate_detail(screening_id):
    conn = get_db_connection()
    item = conn.execute('SELECT * FROM screenings WHERE id = ? AND owner = ?', (screening_id, current_owner())).fetchone()
    conn.close()
    if item is None:
        abort(404)
    return render_template('candidate_detail.html', item=dict(item))


@app.route('/history', methods=['GET'])
@login_required
def history():
    conn = get_db_connection()
    screenings = conn.execute('SELECT * FROM screenings WHERE owner = ? ORDER BY id DESC', (current_owner(),)).fetchall()
    conn.close()
    return render_template('history.html', screenings=screenings)


@app.route('/screen', methods=['POST'])
@login_required
def screen():
    job_id = request.form.get('job_id', type=int)
    job_description = request.form.get('job_description', '').strip()
    uploaded_files = request.files.getlist('resumes')

    if not job_description:
        return render_template('index.html', error='Please add a job description before screening.', jobs=get_jobs(), recent=get_recent(), summary=get_summary(), popular_jobs=POPULAR_JOB_OPTIONS), 400

    if job_id:
        conn = get_db_connection()
        saved_job = conn.execute('SELECT description FROM jobs WHERE id = ?', (job_id,)).fetchone()
        conn.close()
        if saved_job is None:
            return render_template('index.html', error='The selected job no longer exists. Please choose another job.', jobs=get_jobs(), recent=get_recent(), summary=get_summary(), popular_jobs=POPULAR_JOB_OPTIONS), 400
        job_description = saved_job['description']

    if not uploaded_files or all(file.filename == '' for file in uploaded_files):
        return render_template('index.html', error='Please upload at least one resume file.', jobs=get_jobs(), recent=get_recent(), summary=get_summary(), popular_jobs=POPULAR_JOB_OPTIONS), 400

    results = []
    for file in uploaded_files:
        if file.filename == '':
            continue

        original_filename = secure_filename(file.filename)
        if not original_filename or os.path.splitext(original_filename)[1].lower() not in ALLOWED_EXTENSIONS:
            return render_template('index.html', error='Unsupported resume format. Please upload a TXT, PDF, or DOCX file.', jobs=get_jobs(), recent=get_recent(), summary=get_summary(), popular_jobs=POPULAR_JOB_OPTIONS), 400
        filename = f'{uuid.uuid4().hex}_{original_filename}'
        path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(path)

        with open(path, 'rb') as saved_file:
            header = saved_file.read(4)
        ext = os.path.splitext(original_filename)[1].lower()
        if (ext == '.pdf' and header != b'%PDF') or (ext == '.docx' and header[:2] != b'PK'):
            os.remove(path)
            security_log.warning('upload rejected (content does not match extension) name=%r', original_filename)
            return render_template('index.html', error=f'{original_filename} is not a valid {ext[1:].upper()} file.', jobs=get_jobs(), recent=get_recent(), summary=get_summary(), popular_jobs=POPULAR_JOB_OPTIONS), 400

        try:
            text = extract_text_from_file(path)
        finally:
            # Only the extracted text is needed; do not keep the candidate's file on disk.
            try:
                os.remove(path)
            except OSError:
                pass
        if not text or not text.strip():
            return render_template('index.html', error=f'No readable text found in {original_filename}. Upload a text-based TXT, PDF or DOCX resume.', jobs=get_jobs(), recent=get_recent(), summary=get_summary(), popular_jobs=POPULAR_JOB_OPTIONS), 400
        score, skill_matches, keyword_matches, ai_scores = calculate_resume_score(job_description, text)
        top_keywords = get_job_keywords_in_resume(job_description, text)
        all_missing = get_missing_skills(job_description, text, limit=20)
        missing_skills = [m for m in all_missing if m not in SOFT_SKILLS]
        missing_soft = [m for m in all_missing if m in SOFT_SKILLS]
        
        # Extract detailed information
        text_lower = text.lower()
        has_projects = bool(re.search(r'project[s]?[:\s]+', text_lower))
        has_internship = bool(re.search(r'internship|intern[ship]?[:\s]+', text_lower))
        has_certification = bool(re.search(r'certificate|certification|certified|award[s]?[:\s]+', text_lower))
        has_education = bool(re.search(r'\b(?:degree|diploma|bachelor|bachelors|master|masters|b\.?\s?tech|m\.?\s?tech|b\.?\s?e|b\.?\s?sc|m\.?\s?sc|b\.?\s?com|b\.?\s?a|m\.?\s?a|mba|mca|phd|doctorate|graduate|university|college)\b', text_lower))
        
        # Extract details
        project_details = re.findall(r'(?:project[s]?|developed|built|created)[:\s]+([^.\n]{10,80})', text_lower)
        cert_details = re.findall(r'(?:certificate|certification|certified|award)[:\s]+([^.\n]{5,60})', text_lower)
        
        status = get_status_from_score(score)
        suggestion = build_improvement_suggestion(job_description, text, score, ai_scores)

        results.append({
            'name': original_filename,
            'score': score,
            'matches': skill_matches,
            'keywords': top_keywords,
            'missing': missing_skills,
            'missing_soft': missing_soft,
            'status': status,
            'suggestion': suggestion,
            'has_projects': has_projects,
            'has_internship': has_internship,
            'has_certification': has_certification,
            'has_education': has_education,
            'projects': project_details[:3],
            'certifications': cert_details[:3],
            'ai_scores': ai_scores,
        })

    results.sort(key=lambda r: r['score'], reverse=True)
    save_screening_results(job_id, job_description, results)
    return render_template('results.html', results=results, job_description=job_description)


if __name__ == '__main__':
    app.run(debug=FLASK_DEBUG)
