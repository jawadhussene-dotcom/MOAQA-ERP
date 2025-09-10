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
        step = request.form.get('step', '1')
        
        if step == '1':
            # Step 1: Email and password verification
            email = request.form['email']
            password = request.form['password']
            
            user = User.query.filter_by(email=email, user_type='superadmin').first()
            
            if user and user.active and check_password_hash(user.password_hash, password):
                # Generate and send OTP
                otp = generate_otp()
                expires_at = datetime.utcnow() + timedelta(minutes=10)
                
                # Delete old OTP tokens
                OTPToken.query.filter_by(user_id=user.id, purpose='login').delete()
                
                # Create new OTP token
                otp_token = OTPToken(
                    user_id=user.id,
                    token=otp,
                    purpose='login',
                    expires_at=expires_at
                )
                db.session.add(otp_token)
                db.session.commit()
                
                if send_otp_email(email, otp):
                    flash('OTP sent to your email. Please verify to complete login.', 'info')
                    return render_template('auth/superadmin_login.html', step=2, email=email)
                else:
                    flash('Failed to send OTP. Please try again.', 'error')
            else:
                flash('Invalid email or password.', 'error')
        
        elif step == '2':
            # Step 2: OTP verification
            email = request.form['email']
            otp = request.form['otp']
            
            user = User.query.filter_by(email=email, user_type='superadmin').first()
            
            if user:
                otp_token = OTPToken.query.filter_by(
                    user_id=user.id,
                    token=otp,
                    purpose='login',
                    is_used=False
                ).first()
                
                if otp_token and otp_token.expires_at > datetime.utcnow():
                    # Mark OTP as used
                    otp_token.is_used = True
                    db.session.commit()
                    
                    login_user(user)
                    flash('Login successful!', 'success')
                    return redirect(url_for('main.superadmin_dashboard'))
                else:
                    flash('Invalid or expired OTP.', 'error')
                    return render_template('auth/superadmin_login.html', step=2, email=email)
    
    return render_template('auth/superadmin_login.html', step=1)

@auth_bp.route('/enterprise/register', methods=['GET', 'POST'])
def enterprise_register():
    if request.method == 'POST':
        # User data
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        # Enterprise data
        company_name = request.form['company_name']
        contact_person = request.form['contact_person']
        industry = request.form['industry']
        address = request.form['address']
        phone = request.form.get('phone', '')
        
        # Validation
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return render_template('auth/enterprise_register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'error')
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
            address=address,
            phone=phone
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
        
        # Job seeker data
        full_name = request.form['full_name']
        phone = request.form['phone']
        skills = request.form.get('skills', '')
        education = request.form.get('education', '')
        experience = request.form.get('experience', '')
        
        # Validation
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'error')
            return render_template('auth/jobseeker_register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'error')
            return render_template('auth/jobseeker_register.html')
        
        # Handle resume upload
        resume_filename = None
        resume_encrypted_path = None
        
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S_')
                resume_filename = timestamp + filename
                
                # Save and encrypt file
                file_path = os.path.join(current_app.config['UPLOAD_FOLDER'], resume_filename)
                file.save(file_path)
                
                try:
                    resume_encrypted_path = encrypt_file(file_path)
                    os.remove(file_path)  # Remove original file
                except Exception as e:
                    current_app.logger.error(f"Failed to encrypt resume: {e}")
                    flash('Failed to process resume. Please try again.', 'error')
                    return render_template('auth/jobseeker_register.html')
        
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
    flash('You have been logged out.', 'info')
    return redirect(url_for('main.index'))
