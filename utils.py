import os
import hashlib
from cryptography.fernet import Fernet
from flask import current_app
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
from datetime import datetime

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt'}
ALLOWED_IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def allowed_image_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_IMAGE_EXTENSIONS

def get_encryption_key():
    """Generate or retrieve encryption key"""
    key = os.environ.get('FILE_ENCRYPTION_KEY')
    if not key:
        # Generate a key based on app secret (not recommended for production)
        key = Fernet.generate_key()  # Use Fernet's key generation
        current_app.logger.warning("Using auto-generated encryption key. Set FILE_ENCRYPTION_KEY environment variable for production.")
    else:
        key = key.encode()
    return key

def encrypt_file(file_path):
    """Encrypt a file and return the encrypted file path"""
    try:
        # Read original file
        with open(file_path, 'rb') as f:
            file_data = f.read()
        
        # Encrypt data
        key = get_encryption_key()
        fernet = Fernet(key)
        encrypted_data = fernet.encrypt(file_data)
        
        # Save encrypted file
        encrypted_path = file_path + '.enc'
        with open(encrypted_path, 'wb') as f:
            f.write(encrypted_data)
        
        return encrypted_path
    except Exception as e:
        current_app.logger.error(f"File encryption failed: {e}")
        raise

def decrypt_file(encrypted_path):
    """Decrypt a file and return the temporary decrypted file path"""
    try:
        # Read encrypted file
        with open(encrypted_path, 'rb') as f:
            encrypted_data = f.read()
        
        # Decrypt data
        key = get_encryption_key()
        fernet = Fernet(key)
        decrypted_data = fernet.decrypt(encrypted_data)
        
        # Save temporary decrypted file
        temp_path = encrypted_path.replace('.enc', '.temp')
        with open(temp_path, 'wb') as f:
            f.write(decrypted_data)
        
        return temp_path
    except Exception as e:
        current_app.logger.error(f"File decryption failed: {e}")
        raise

# --- Resume parsing (very basic heuristics) ---

def parse_plain_text_resume(text):
    """Parse a plain text resume into sections; returns dict with summary, skills, experience, education.
    This is a simple heuristic split; can be replaced with advanced NLP later.
    """
    lines = [l.strip() for l in (text or '').splitlines() if l.strip()]
    content = "\n".join(lines)
    lower = content.lower()

    def extract_section(keyword_list):
        idx = -1
        for k in keyword_list:
            idx = lower.find(k)
            if idx != -1:
                break
        return idx

    # naive positions
    pos_skills = extract_section(['\nskills', ' skills'])
    pos_exp = extract_section(['\nexperience', ' work experience'])
    pos_edu = extract_section(['\neducation'])

    result = { 'summary': None, 'skills': [], 'experience': [], 'education': [] }

    def slice_text(start, end):
        if start == -1:
            return ''
        if end == -1:
            return content[start:]
        return content[start:end]

    # summary assumed as first 3-5 lines
    result['summary'] = " ".join(lines[:5])[:600]

    # skills: split on commas/newlines from skills section
    skills_text = slice_text(pos_skills, min(x for x in [pos_exp, pos_edu] if x != -1) if any(i != -1 for i in [pos_exp, pos_edu]) else -1)
    if skills_text:
        tokens = [t.strip(' -•\t') for t in skills_text.split(',')]
        tokens = [t for t in tokens if 1 < len(t) <= 50]
        result['skills'] = list({t for t in tokens})[:50]

    # simple placeholders; real parsing requires structured patterns
    if pos_exp != -1:
        result['experience'] = [{'company': 'Company', 'role': 'Role', 'start': '', 'end': '', 'description': '...'}]
    if pos_edu != -1:
        result['education'] = [{'institution': 'Institution', 'degree': 'Degree', 'start': '', 'end': '', 'details': ''}]
    return result

# --- PDF export for resume ---

def export_resume_pdf(resume_data, output_path):
    """Create a simple PDF using reportlab from structured resume_data."""
    c = canvas.Canvas(output_path, pagesize=LETTER)
    width, height = LETTER
    x, y = 50, height - 50

    def draw_text(text, size=12, bold=False, dy=16):
        nonlocal y
        if y < 80:
            c.showPage()
            y = height - 50
        c.setFont('Helvetica-Bold' if bold else 'Helvetica', size)
        for line in (text or '').split('\n'):
            c.drawString(x, y, line[:120])
            y -= dy

    draw_text(resume_data.get('full_name', 'Your Name'), size=18, bold=True, dy=22)
    draw_text(resume_data.get('headline', ''), size=12)
    y -= 8

    summary = resume_data.get('summary') or ''
    if summary:
        draw_text('Summary', size=14, bold=True, dy=20)
        draw_text(summary, size=11, dy=14)
        y -= 8

    skills = resume_data.get('skills') or []
    if skills:
        draw_text('Skills', size=14, bold=True, dy=20)
        draw_text(', '.join(skills[:50]), size=11, dy=14)
        y -= 8

    experience = resume_data.get('experience') or []
    if experience:
        draw_text('Experience', size=14, bold=True, dy=20)
        for exp in experience[:10]:
            title = f"{exp.get('role','')} - {exp.get('company','')} ({exp.get('start','')} - {exp.get('end','')})"
            draw_text(title, size=12, bold=True, dy=16)
            draw_text(exp.get('description',''), size=11, dy=14)
        y -= 8

    education = resume_data.get('education') or []
    if education:
        draw_text('Education', size=14, bold=True, dy=20)
        for edu in education[:10]:
            title = f"{edu.get('degree','')} - {edu.get('institution','')} ({edu.get('start','')} - {edu.get('end','')})"
            draw_text(title, size=12, bold=True, dy=16)
            draw_text(edu.get('details',''), size=11, dy=14)

    c.save()
    return output_path

# --- Consent logging helper ---

def log_consent(db, ConsentLog, user_id, action, consent_text, ip_address, user_agent):
    entry = ConsentLog(
        user_id=user_id,
        action=action,
        consent_text=consent_text,
        ip_address=ip_address,
        user_agent=user_agent
    )
    db.session.add(entry)
    db.session.commit()
    return entry
