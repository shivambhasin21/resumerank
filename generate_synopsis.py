import os
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT

# Initialize Document
doc = Document()

# Page Setup (A4: 8.27" x 11.69", Margins: Left 1.5", Right/Top/Bottom 1.0")
for section in doc.sections:
    section.page_width = Inches(8.27)
    section.page_height = Inches(11.69)
    section.top_margin = Inches(1.0)
    section.bottom_margin = Inches(1.0)
    section.left_margin = Inches(1.5)
    section.right_margin = Inches(1.0)

# Base Formatting
style = doc.styles['Normal']
font = style.font
font.name = 'Times New Roman'
font.size = Pt(12)
font.color.rgb = RGBColor(0, 0, 0)

def add_heading_1(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(14)
    run.bold = True
    return p

def add_heading_2(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    run.bold = True
    return p

def add_heading_3(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    run.italic = True
    return p

def add_body_p(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run(text)
    run.font.name = 'Times New Roman'
    run.font.size = Pt(12)
    return p

# ==================== PAGE 1: TITLE PAGE ====================
p_title = doc.add_paragraph()
p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER

r = p_title.add_run("MINOR PROJECT SYNOPSIS\n")
r.bold = True
r.font.size = Pt(18)

r_name = p_title.add_run("AI-Based Resume Screening System\n\n")
r_name.bold = True
r_name.italic = True
r_name.font.size = Pt(20)

r_sub = p_title.add_run("Submitted in partial fulfillment of the requirements\nfor the award of the degree of\n")
r_sub.italic = True
r_sub.font.size = Pt(14)

r_deg = p_title.add_run("Bachelor of Technology\nin\nInformation Technology\n\n")
r_deg.bold = True
r_deg.font.size = Pt(16)

# Table for Supervisor and Student Info
tbl_info = doc.add_table(rows=1, cols=2)
tbl_info.alignment = WD_TABLE_ALIGNMENT.CENTER
c_left, c_right = tbl_info.cell(0, 0), tbl_info.cell(0, 1)

p_sup = c_left.paragraphs[0]
p_sup.add_run("Supervisor:\n").bold = True
p_sup.add_run("_________________________\n")
p_sup.add_run("_________________________\n")
p_sup.add_run("Department of IT")

p_stu = c_right.paragraphs[0]
p_stu.alignment = WD_ALIGN_PARAGRAPH.RIGHT
p_stu.add_run("Submitted by:\n").bold = True
p_stu.add_run("Shivam Bhasin\n")
p_stu.add_run("Roll No: 00815603123\n")

doc.add_paragraph().paragraph_format.space_after = Pt(18)

p_inst = doc.add_paragraph()
p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
p_inst.add_run("Department of Information Technology\n").bold = True
r_col = p_inst.add_run("Dr. Akhilesh Das Gupta Institute of Professional Studies\n(Formerly ADGITM)\n")
r_col.bold = True
r_col.font.size = Pt(15)
p_inst.add_run("FC-26, SHASTRI PARK, NEW DELHI\n\n").font.size = Pt(12)
p_inst.add_run("Affiliated to\n").font.size = Pt(12)
r_uni = p_inst.add_run("GURU GOBIND SINGH INDRAPRASTHA UNIVERSITY\n")
r_uni.bold = True
r_uni.font.size = Pt(16)
p_inst.add_run("Sector - 16C Dwarka, Delhi - 110075, India\n\n").font.size = Pt(12)
p_inst.add_run("Academic Session: 2026–2027\nAugust 2026").bold = True

doc.add_page_break()

# ==================== PAGE 2: CERTIFICATE ====================
p_cert_title = doc.add_paragraph()
p_cert_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r_ct = p_cert_title.add_run("CERTIFICATE\n")
r_ct.bold = True
r_ct.font.size = Pt(18)

add_body_p("This is to certify that the Minor Project Synopsis titled \"AI-Based Resume Screening System\" submitted by Shivam Bhasin (Roll No: 00815603123) in partial fulfillment of the requirements for the award of the degree of Bachelor of Technology in Information Technology at Dr. Akhilesh Das Gupta Institute of Professional Studies (Affiliated to Guru Gobind Singh Indraprastha University, New Delhi) is an authentic record of work carried out under guidance and supervision.")

add_body_p("The results embodied in this synopsis have not been submitted to any other University or Institute for the award of any degree or diploma.")

doc.add_paragraph().paragraph_format.space_after = Pt(40)

# Signatures Table
tbl_sig = doc.add_table(rows=2, cols=2)
tbl_sig.alignment = WD_TABLE_ALIGNMENT.CENTER

p_sig1 = tbl_sig.cell(0, 0).paragraphs[0]
p_sig1.add_run("_________________________\n").bold = True
p_sig1.add_run("Supervisor Name & Designation\n")
p_sig1.add_run("Department of IT")

p_sig2 = tbl_sig.cell(0, 1).paragraphs[0]
p_sig2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
p_sig2.add_run("_________________________\n").bold = True
p_sig2.add_run("Head of Department (HOD)\n")
p_sig2.add_run("Department of IT")

doc.add_page_break()

# ==================== PAGE 3: TABLE OF CONTENTS ====================
p_toc_head = doc.add_paragraph()
p_toc_head.alignment = WD_ALIGN_PARAGRAPH.CENTER
r_toc = p_toc_head.add_run("TABLE OF CONTENTS\n")
r_toc.bold = True
r_toc.font.size = Pt(16)

toc_items = [
    ("1. Introduction", "1"),
    ("    1.1 Background and Motivation", "1"),
    ("2. Problem Statement", "1"),
    ("3. Objectives", "2"),
    ("4. Proposed Methodology", "2"),
    ("    4.1 System Architecture Workflow", "2"),
    ("    4.2 Operational Modules", "3"),
    ("        4.2.1 Document Ingestion and Parsing", "3"),
    ("        4.2.2 Text Preprocessing and Feature Extraction", "3"),
    ("        4.2.3 Match Scoring and Classification", "3"),
    ("5. Tools and Technologies", "4"),
    ("6. Expected Outcomes", "4"),
    ("7. Applications / Use Cases", "4"),
    ("8. Work Plan / Timeline", "5"),
    ("9. Conclusion", "5"),
    ("10. References", "5"),
]

for item, page in toc_items:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    run_item = p.add_run(f"{item:<60}")
    run_dots = p.add_run(" . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . ")
    run_page = p.add_run(f" {page}")
    run_item.font.name = run_dots.font.name = run_page.font.name = 'Times New Roman'
    run_item.font.size = run_dots.font.size = run_page.font.size = Pt(11)

doc.add_page_break()

# ==================== PAGES 4-6: SYNOPSIS CONTENT ====================

add_heading_1("1. Introduction")
add_body_p("In recent years, corporate recruitment processes have faced unprecedented challenges due to high volumes of job applications. Manual resume screening is labor-intensive, time-consuming, and susceptible to cognitive bias. The AI-Based Resume Screening System addresses these issues by automating the parsing, feature extraction, and candidate-job matching workflow using modern Natural Language Processing (NLP) techniques.")
add_body_p("The system processes candidate resumes submitted in various formats (such as PDF and DOCX), extracts structured entity information, computes similarity metrics against target Job Descriptions (JD), and generates objective candidate ratings. Built on top of Python and Flask, the web platform delivers an efficient interface for recruiters to rank applicants and review analytics seamlessly.")

add_heading_2("1.1 Background and Motivation")
add_body_p("Traditional recruitment workflows require human resource professionals to manually read hundreds of resumes for a single opening. This bottleneck delays hiring timelines and often leads to inconsistent candidate evaluations. Automating resume analysis using modern data science pipelines streamlines talent acquisition and enhances evaluation transparency.")

add_heading_1("2. Problem Statement")
add_body_p("Conventional talent acquisition workflows rely heavily on manual keyword inspection, which suffers from several critical drawbacks:")
add_body_p("• Inefficiency: Reviewing large volumes of resumes requires significant labor hours.")
add_body_p("• Keyword Misalignment: Standard string-matching tools fail to capture contextual semantics and skills synonyms.")
add_body_p("• Unstructured Data Complexity: Resumes vary significantly in formatting, typography, and structure, complicating automated parsing.")
add_body_p("• Subjective Bias: Human evaluations are susceptible to unconscious bias, leading to inconsistent candidate shortlisting.")

add_heading_1("3. Objectives")
add_body_p("The primary objectives of the AI-Based Resume Screening System are:")
add_body_p("1. Design and develop a web application using Flask for managing job postings and candidate applications.")
add_body_p("2. Implement automated document parsing to extract textual data from PDF and DOCX resume formats.")
add_body_p("3. Develop an NLP-based matching algorithm to evaluate keyword coverage and semantic similarity between candidate profiles and job requirements.")
add_body_p("4. Build a dynamic analytics dashboard providing candidate scoring, categorical fit classification (e.g., Excellent Fit, Good Fit, Borderline, Reject), and recruiting metrics.")
add_body_p("5. Ensure privacy-conscious data handling and responsive user interface delivery using standard web technologies.")

add_heading_1("4. Proposed Methodology")
add_body_p("The proposed system follows a modular architecture divided into four main layers: Data Ingestion, Text Processing and Feature Extraction, Match Scoring Engine, and User Presentation.")

add_heading_2("4.1 System Architecture Workflow")
add_body_p("[ User Upload (PDF/DOCX) ] ---> [ Text Extraction Module ] ---> [ Preprocessing & Vectorization ]\n                                                                          |\n[ Job Description ] -------------> [ Feature Extraction Module ] -------> [ Match Scoring Engine ]\n                                                                          |\n                                                                          v\n[ Analytics Dashboard ] <--- [ Categorical Classification ] <------------- [ Fit Score Computation ]")

add_heading_2("4.2 Operational Modules")
add_heading_3("4.2.1 Document Ingestion and Parsing")
add_body_p("Resumes uploaded by applicants are received by the Flask backend and processed using dedicated parser modules (PyPDF2 for PDF and python-docx for DOCX files) to extract raw text content while filtering out unsupported structural elements.")

add_heading_3("4.2.2 Text Preprocessing and Feature Extraction")
add_body_p("The raw extracted text undergoes standard text cleaning, including lowercasing, punctuation stripping, stop-word removal, and tokenization. Key domain terms, technical skill sets, and experience indicators are isolated for feature evaluation.")

add_heading_3("4.2.3 Match Scoring and Classification")
add_body_p("The engine evaluates candidate relevance using a weighted combination of skill matching, experience indicators, education and certification evidence, and TF-IDF cosine similarity. Based on the calculated score, candidates are classified into four fit tiers: Excellent Fit (80–100), Good Fit (65–79), Borderline (45–64), or Reject (0–44).")

add_heading_1("5. Tools and Technologies")
add_body_p("• Programming Language: Python 3.x")
add_body_p("• Web Framework: Flask, Jinja2 Templates")
add_body_p("• Frontend Styling: HTML5, CSS3 (Custom responsive layout)")
add_body_p("• Document Processing: PyPDF2, python-docx")
add_body_p("• Data & Machine Learning Libraries: scikit-learn (TfidfVectorizer and cosine similarity)")
add_body_p("• Development Environment: VS Code, Git, and Gunicorn for deployment")

add_heading_1("6. Expected Outcomes")
add_body_p("• Functional Automated Screening Engine: Rapid candidate evaluation reducing initial screening time significantly.")
add_body_p("• Candidate Fit Categorization: Instant categorizations providing clear visual feedback on candidate suitability.")
add_body_p("• Recruiter Analytics Dashboard: Comprehensive metrics showing total applicants, distribution across fit tiers, and individual score breakdowns.")
add_body_p("• Standardized Evaluation Workflow: Consistent, objective assessment of applicant capabilities based on job description criteria.")

add_heading_1("7. Applications / Use Cases")
add_body_p("• Corporate HR Departments: Accelerates preliminary candidate screening for high-volume recruitment drives.")
add_body_p("• Recruitment & Staffing Agencies: Automates candidate shortlisting across varied client requirements.")
add_body_p("• Academic Placement Cells: Helps institutional placement teams assess student resume readiness against industry postings.")

add_heading_1("8. Work Plan / Timeline")

# Structured Work Plan Table
tbl_plan = doc.add_table(rows=6, cols=3)
tbl_plan.alignment = WD_TABLE_ALIGNMENT.CENTER
headers = ["Phase", "Duration", "Key Deliverables & Activities"]

for i, h in enumerate(headers):
    cell = tbl_plan.cell(0, i)
    cell.paragraphs[0].add_run(h).bold = True

data = [
    ("Phase 1", "Weeks 1–2", "Problem definition, literature survey, and system requirements analysis."),
    ("Phase 2", "Weeks 3–4", "System design, architecture planning, and document parsing engine setup."),
    ("Phase 3", "Weeks 5–7", "Matching algorithm development, feature extraction, and classification engine."),
    ("Phase 4", "Weeks 8–10", "Flask backend integration, routing, and recruiter dashboard UI design."),
    ("Phase 5", "Weeks 11–12", "System testing, performance optimization, documentation, and final report.")
]

for row_idx, row_data in enumerate(data, start=1):
    for col_idx, cell_value in enumerate(row_data):
        tbl_plan.cell(row_idx, col_idx).paragraphs[0].add_run(cell_value)

doc.add_paragraph().paragraph_format.space_after = Pt(12)

add_heading_1("9. Conclusion")
add_body_p("The proposed AI-Based Resume Screening System provides an automated solution to traditional resume evaluation challenges. By combining text parsing with natural language processing algorithms, the system minimizes manual review effort, enhances candidate ranking objective criteria, and provides recruiters with actionable analytics. Future enhancements will explore deep learning context embeddings and multi-language parsing capability.")

add_heading_1("10. References")
add_body_p("1. Jurafsky, D., & Martin, J. H. (2023). Speech and Language Processing. Pearson.")
add_body_p("2. Flask Documentation: https://flask.palletsprojects.com/")
add_body_p("3. Scikit-learn Machine Learning in Python: https://scikit-learn.org/")
add_body_p("4. Bird, S., Klein, E., & Loper, E. (2009). Natural Language Processing with Python. O'Reilly Media.")

# Save Updated File
doc.save("AI_Based_Resume_Screening_System_Synopsis_Complete.docx")
print("Successfully generated official document: AI_Based_Resume_Screening_System_Synopsis_Complete.docx")