import os
import random
import string
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, flash, redirect, url_for, current_app
from flask_login import login_user, logout_user, login_required, current_user
from flask_mail import Message
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from app import db, mail
from models import User, EnterpriseProfile, JobSeekerProfile, OTPToken
from utils import allowed_file, encrypt_file

auth_bp = Blueprint('auth', __name__, url_prefix='')

def generate_otp():
    return ''.join(random.choices(string.digits, k=6))

def send_otp_email(email, otp, purpose='login'):
    subject = f"MOAQA - Your OTP for {purpose}"
    body = f"""
    Your OTP for {purpose} is: {otp}
    
    This OTP will expire in 10 minutes.
    
    If you didn't request this, please ignore this email.
    
    Best regards,
    MOAQA Team
    """
    
    try:
        msg = Message(subject=subject, recipients=[email], body=body)
        mail.send(msg)
        return True
    except Exception as e:
        current_app.logger.error(f"Failed to send OTP email: {e}")
        return False

@auth_bp.route('/superadmin/login', methods=['GET', 'POST'])
def superadmin_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        user = User.query.filter_by(email=email, user_type='superadmin').first()
        
        if user and user.active and check_password_hash(user.password_hash, password):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('main.superadmin_dashboard'))
        else:
            flash('Invalid email or password.', 'error')
    
    return render_template('auth/superadmin_login.html')

@auth_bp.route('/enterprise/register', methods=['GET', 'POST'])
def enterprise_register():
    if request.method == 'POST':
        # User data
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Enterprise data
        company_name = request.form['company_name']
        contact_person = request.form['contact_person']
        industry = request.form['industry']
        phone = request.form.get('phone', '')
        
        # Address data
        office_no = request.form.get('office_no', '')
        building = request.form.get('building', '')
        street = request.form.get('street', '')
        city = request.form.get('city', '')
        zip_code = request.form.get('zip_code', '')
        state = request.form.get('state', '')
        country = request.form.get('country', '')
        
        # Validation
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return render_template('auth/enterprise_register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'error')
            return render_template('auth/enterprise_register.html')
        
        # Password confirmation validation
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('auth/enterprise_register.html')
        
        # Create user
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            user_type='enterprise'
        )
        db.session.add(user)
        db.session.flush()  # Get user ID
        
        # Create enterprise profile
        enterprise = EnterpriseProfile(
            user_id=user.id,
            company_name=company_name,
            contact_person=contact_person,
            industry=industry,
            phone=phone,
            office_no=office_no,
            building=building,
            street=street,
            city=city,
            zip_code=zip_code,
            state=state,
            country=country
        )
        db.session.add(enterprise)
        db.session.commit()
        
        flash('Registration successful! You can now login.', 'success')
        return redirect(url_for('auth.enterprise_login'))
    
    return render_template('auth/enterprise_register.html')

@auth_bp.route('/enterprise/login', methods=['GET', 'POST'])
def enterprise_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        user = User.query.filter_by(email=email, user_type='enterprise').first()
        
        if user and user.active and check_password_hash(user.password_hash, password):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('main.enterprise_dashboard'))
        else:
            flash('Invalid email or password.', 'error')
    
    return render_template('auth/enterprise_login.html')

@auth_bp.route('/jobseeker/register', methods=['GET', 'POST'])
def jobseeker_register():
    if request.method == 'POST':
        # User data
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        full_name = request.form['full_name']
        
        # Job seeker data - simplified registration
        phone = ''  # Empty phone number
        skills = ''  # Empty skills
        education = ''  # Empty education
        experience = ''  # Empty experience
        
        # Validation
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return render_template('auth/jobseeker_register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'error')
            return render_template('auth/jobseeker_register.html')
        
        # Password confirmation validation
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('auth/jobseeker_register.html')
        
        # Username and Full Name letters in password validation
        all_name_letters = ''.join([c for c in (username + ' ' + full_name).lower() if c.isalpha()])
        password_lower = password.lower()
        has_name_letters = any(letter in password_lower for letter in all_name_letters)
        
        if not has_name_letters:
            flash('Password must contain letters from your username or full name.', 'error')
            return render_template('auth/jobseeker_register.html')
        
        # No resume upload in simplified registration
        resume_filename = None
        resume_encrypted_path = None
        
        # Create user
        user = User(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            user_type='jobseeker'
        )
        db.session.add(user)
        db.session.flush()  # Get user ID
        
        # Create job seeker profile
        jobseeker = JobSeekerProfile(
            user_id=user.id,
            full_name=full_name,
            phone=phone,
            skills=skills,
            education=education,
            experience=experience,
            resume_filename=resume_filename,
            resume_encrypted_path=resume_encrypted_path
        )
        db.session.add(jobseeker)
        db.session.commit()
        
        flash('Registration successful! You can now login.', 'success')
        return redirect(url_for('auth.jobseeker_login'))
    
    return render_template('auth/jobseeker_register.html')

@auth_bp.route('/jobseeker/login', methods=['GET', 'POST'])
def jobseeker_login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        user = User.query.filter_by(email=email, user_type='jobseeker').first()
        
        if user and user.active and check_password_hash(user.password_hash, password):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('main.jobseeker_dashboard'))
        else:
            flash('Invalid email or password.', 'error')
    
    return render_template('auth/jobseeker_login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.index'))
