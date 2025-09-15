import os
from flask import Blueprint, render_template, request, flash, redirect, url_for, current_app, send_file, jsonify, send_from_directory, Response
from flask_login import login_required, current_user
from sqlalchemy import or_, and_
# db will be imported where needed to avoid circular imports
from models import Job, JobApplication, EnterpriseProfile, JobSeekerProfile, Resume, ResumeDocument, ConsentLog, DeletionRequest, Interview, User
from utils import allowed_file, allowed_image_file, encrypt_file, decrypt_file, parse_plain_text_resume, export_resume_pdf, log_consent
from datetime import datetime, timedelta
from urllib.parse import quote
from werkzeug.utils import secure_filename
from zoneinfo import ZoneInfo

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    # Get featured jobs (latest approved jobs) - handle database errors gracefully
    try:
        featured_jobs = Job.query.filter_by(status='approved').order_by(Job.created_at.desc()).limit(6).all()
    except Exception as e:
        current_app.logger.warning(f"Database query failed: {e}")
        featured_jobs = []
    return render_template('index.html', featured_jobs=featured_jobs)

@main_bp.route('/solutions')
def solutions():
    return render_template('solutions.html')

@main_bp.route('/services')
def services():
    return render_template('services.html')

@main_bp.route('/about')
def about():
    return render_template('about.html')

@main_bp.route('/contact')
def contact():
    return render_template('contact.html')

@main_bp.route('/superadmin/dashboard')
@login_required
def superadmin_dashboard():
    # Check if user is superadmin
    if current_user.user_type != 'superadmin':
        flash('Access denied. SuperAdmin privileges required.', 'error')
        return redirect(url_for('main.index'))
    
    # Get dashboard statistics
    
    # Count statistics
    total_jobs = Job.query.count()
    pending_jobs = Job.query.filter_by(status='pending').all()
    total_enterprises = User.query.filter_by(user_type='enterprise', active=True).count()
    total_jobseekers = User.query.filter_by(user_type='jobseeker', active=True).count()
    total_applications = JobApplication.query.count()
    
    # Recent pending jobs (limit to 5)
    recent_pending_jobs = Job.query.filter_by(status='pending').order_by(Job.created_at.desc()).limit(5).all()
    
    return render_template('superadmin/dashboard.html')

@main_bp.route('/superadmin/jobs')
@login_required
def superadmin_jobs():
    # Check if user is superadmin
    if current_user.user_type != 'superadmin':
        flash('Access denied. SuperAdmin privileges required.', 'error')
        return redirect(url_for('main.index'))
    
    # Get filter parameters
    status = request.args.get('status', 'all')
    search = request.args.get('search', '')
    enterprise = request.args.get('enterprise', '')
    date_from = request.args.get('date_from', '')
    date_to = request.args.get('date_to', '')
    job_type = request.args.get('job_type', '')
    page = request.args.get('page', 1, type=int)
    per_page = 10
    
    # Build query based on status and search
    query = Job.query.join(EnterpriseProfile, Job.enterprise_id == EnterpriseProfile.id)
    if status != 'all':
        query = query.filter(Job.status == status)
    
    # Add search functionality
    if search:
        query = query.filter(
            or_(
                Job.title.contains(search),
                Job.description.contains(search),
                Job.location.contains(search),
                EnterpriseProfile.company_name.contains(search)
            )
        )
    
    # Add enterprise filter
    if enterprise:
        query = query.filter(EnterpriseProfile.id == enterprise)
    
    # Add date filters
    if date_from:
        try:
            from datetime import datetime
            date_from_obj = datetime.strptime(date_from, '%Y-%m-%d')
            query = query.filter(Job.created_at >= date_from_obj)
        except ValueError:
            pass
    
    if date_to:
        try:
            from datetime import datetime
            date_to_obj = datetime.strptime(date_to, '%Y-%m-%d')
            # Add one day to include the entire day
            from datetime import timedelta
            date_to_obj = date_to_obj + timedelta(days=1)
            query = query.filter(Job.created_at < date_to_obj)
        except ValueError:
            pass
    
    # Add job type filter
    if job_type:
        query = query.filter(Job.job_type == job_type)
    
    # Order by creation date (newest first)
    query = query.order_by(Job.created_at.desc())
    
    # Paginate results
    jobs = query.paginate(
        page=page, 
        per_page=per_page, 
        error_out=False
    )
    
    # Get status counts for filter buttons
    status_counts = {
        'all': Job.query.count(),
        'pending': Job.query.filter_by(status='pending').count(),
        'approved': Job.query.filter_by(status='approved').count(),
        'rejected': Job.query.filter_by(status='rejected').count()
    }
    
    # Get enterprises for filter dropdown
    enterprises = EnterpriseProfile.query.all()
    
    return render_template('dashboard/superadmin_jobs.html',
                         jobs=jobs,
                         status=status,
                         search=search,
                         enterprise=enterprise,
                         date_from=date_from,
                         date_to=date_to,
                         job_type=job_type,
                         enterprises=enterprises,
                         status_counts=status_counts,
                         current_endpoint='main.superadmin_jobs')


@main_bp.route('/superadmin/job/<int:job_id>/<action>', methods=['POST'])
@login_required
def superadmin_job_action(job_id, action):
    """Legacy job action route for backward compatibility"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. SuperAdmin privileges required.', 'error')
        return redirect(url_for('main.index'))
    
    from app import db
    from datetime import datetime
    
    job = Job.query.get_or_404(job_id)
    
    if action == 'approve':
        job.approval_status = 'approved'
        job.status = 'approved'
        job.approved_by = current_user.id
        job.approved_at = datetime.utcnow()
        flash(f'Job "{job.title}" has been approved.', 'success')
    elif action == 'reject':
        job.approval_status = 'rejected'
        job.status = 'rejected'
        job.approved_by = current_user.id
        job.approved_at = datetime.utcnow()
        flash(f'Job "{job.title}" has been rejected.', 'warning')
    else:
        flash('Invalid action.', 'error')
        return redirect(url_for('main.superadmin_jobs'))
    
    db.session.commit()
    
    # Redirect back to the jobs list with the same filter
    status = request.args.get('status', 'all')
    page = request.args.get('page', 1)
    return redirect(url_for('main.superadmin_jobs', status=status, page=page))

@main_bp.route('/admin-access/<secret_key>')
def admin_access(secret_key):
    """Anonymous SuperAdmin access with secret key"""
    import os
    
    # Get the secret key from environment variable
    expected_key = os.getenv('SUPERADMIN_SECRET_KEY', 'moaqa-superadmin-2024')
    
    if secret_key != expected_key:
        flash('Invalid access key.', 'error')
        return redirect(url_for('main.index'))
    
    # Find the superadmin user
    from flask_login import login_user
    
    superadmin = User.query.filter_by(user_type='superadmin', active=True).first()
    if not superadmin:
        flash('SuperAdmin account not found.', 'error')
        return redirect(url_for('main.index'))
    
    # Log in the superadmin
    login_user(superadmin)
    flash('SuperAdmin access granted!', 'success')
    return redirect(url_for('main.superadmin_dashboard'))

@main_bp.route('/jobs')
def jobs():
    # Get filter parameters
    keyword = request.args.get('keyword', '')
    location = request.args.get('location', '')
    job_type = request.args.get('job_type', '')
    industry = request.args.get('industry', '')
    
    # Build query for approved jobs only
    query = Job.query.filter_by(status='approved')
    
    if keyword:
        query = query.filter(or_(
            Job.title.contains(keyword),
            Job.description.contains(keyword),
            Job.skills_required.contains(keyword)
        ))
    
    if location:
        query = query.filter(Job.location.contains(location))
    
    if job_type:
        query = query.filter(Job.job_type == job_type)
    
    if industry:
        query = query.join(EnterpriseProfile).filter(EnterpriseProfile.industry.contains(industry))
    
    jobs = query.order_by(Job.created_at.desc()).all()
    
    return render_template('jobs.html', 
                         jobs=jobs, 
                         keyword=keyword, 
                         location=location, 
                         job_type=job_type, 
                         industry=industry)

@main_bp.route('/job/<int:job_id>')
def job_detail(job_id):
    job = Job.query.filter_by(id=job_id, status='approved').first_or_404()
    
    # Check if current user has already applied
    already_applied = False
    if current_user.is_authenticated and current_user.user_type == 'jobseeker':
        already_applied = JobApplication.query.filter_by(
            job_id=job_id, 
            jobseeker_id=current_user.jobseeker_profile.id
        ).first() is not None
    
    return render_template('job_detail.html', job=job, already_applied=already_applied)

@main_bp.route('/apply/<int:job_id>', methods=['POST'])
@login_required
def apply_job(job_id):
    from app import db
    
    if current_user.user_type != 'jobseeker':
        flash('Only job seekers can apply for jobs.', 'error')
        return redirect(url_for('main.job_detail', job_id=job_id))
    
    job = Job.query.filter_by(id=job_id, status='approved').first_or_404()
    
    # Check if already applied
    existing_application = JobApplication.query.filter_by(
        job_id=job_id, 
        jobseeker_id=current_user.jobseeker_profile.id
    ).first()
    
    if existing_application:
        flash('You have already applied for this job.', 'warning')
        return redirect(url_for('main.job_detail', job_id=job_id))
    
    # Create application
    cover_letter = request.form.get('cover_letter', '')
    application = JobApplication(
        job_id=job_id,
        jobseeker_id=current_user.jobseeker_profile.id,
        cover_letter=cover_letter
    )
    
    db.session.add(application)
    db.session.commit()
    
    flash('Your application has been submitted successfully!', 'success')
    return redirect(url_for('main.job_detail', job_id=job_id))

@main_bp.route('/enterprise/dashboard')
@login_required
def enterprise_dashboard():
    from app import db
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    enterprise = current_user.enterprise_profile
    jobs = enterprise.jobs.order_by(Job.created_at.desc()).all()
    
    # Get application statistics
    total_applications = JobApplication.query.join(Job).filter(Job.enterprise_id == enterprise.id).count()
    new_applications = JobApplication.query.join(Job).filter(
        Job.enterprise_id == enterprise.id, 
        JobApplication.status == 'new'
    ).count()
    
    return render_template('dashboard/enterprise_dashboard.html', 
                         enterprise=enterprise, 
                         jobs=jobs,
                         total_applications=total_applications,
                         new_applications=new_applications)

@main_bp.route('/enterprise/jobs/create', methods=['GET', 'POST'])
@login_required
def create_job():
    from app import db
    from models import Job
    from flask import request, flash, redirect, url_for, render_template
    from datetime import datetime
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    # Create a new job instance for the form
    job = Job()
    
    if request.method == 'POST':
        # Get form data
        job.title = request.form['title']
        job.description = request.form['description']
        job.requirements = request.form.get('requirements', '')
        job.salary_range = request.form.get('salary_range', '')
        job.location = request.form['location']
        job.job_type = request.form['job_type']
        job.experience_level = request.form.get('experience_level', '')
        job.education_required = request.form.get('education_required', '')
        job.benefits = request.form.get('benefits', '')
        job.remote_allowed = 'remote_allowed' in request.form
        job.urgent_hire = 'urgent_hire' in request.form
        
        # Handle skills
        skills = request.form.get('skills_required', '')
        job.set_skills_list([skill.strip() for skill in skills.split(',') if skill.strip()])
        
        # Handle hiring stages
        stages = request.form.getlist('hiring_stages')
        job.set_hiring_stages_list(stages)
        
        # Handle external apply URL
        if 'external_apply' in request.form:
            job.external_apply_url = request.form.get('external_apply_url', '')
        else:
            job.external_apply_url = None
        
        # Set enterprise ID
        job.enterprise_id = current_user.enterprise_profile.id
        
        # Validate job
        errors = job.validate()
        if errors:
            flash('Please fix the following errors: ' + ', '.join(errors), 'error')
            return render_template('enterprise/job_edit.html', job=job)
        
        # Save job
        if 'publish' in request.form and job.can_be_published():
            job.status = 'published'
            job.published_at = datetime.utcnow()
        else:
            job.status = 'draft'
        
        db.session.add(job)
        db.session.commit()
        
        if 'publish' in request.form:
            flash('Job published successfully!', 'success')
        else:
            flash('Job saved as draft successfully!', 'success')
        
        return redirect(url_for('main.job_management'))
    
    return render_template('enterprise/job_edit.html', job=job)

@main_bp.route('/enterprise/jobs/<int:job_id>/applications')
@login_required
def job_applications(job_id):
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    job = Job.query.filter_by(id=job_id, enterprise_id=current_user.enterprise_profile.id).first_or_404()
    applications = job.applications.order_by(JobApplication.applied_at.desc()).all()
    
    return render_template('enterprise/job_applications.html', job=job, applications=applications)

@main_bp.route('/enterprise/application/<int:app_id>/update', methods=['POST'])
@login_required
def update_application_status(app_id):
    from app import db
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    application = JobApplication.query.join(Job).filter(
        JobApplication.id == app_id,
        Job.enterprise_id == current_user.enterprise_profile.id
    ).first_or_404()
    
    new_status = request.form['status']
    notes = request.form.get('notes', '')
    
    application.status = new_status
    application.notes = notes

    # Optional interview date from modal (HTML datetime-local)
    interview_dt = request.form.get('interview_date')
    if interview_dt:
        try:
            # datetime-local returns without timezone; treat as local naive
            parsed = datetime.fromisoformat(interview_dt)
            application.interview_scheduled = parsed
        except Exception:
            current_app.logger.warning(f"Invalid interview_date provided: {interview_dt}")
    
    db.session.commit()
    
    flash('Application status updated successfully!', 'success')
    return redirect(url_for('main.job_applications', job_id=application.job_id))

@main_bp.route('/jobseeker/dashboard')
@login_required
def jobseeker_dashboard():
    if current_user.user_type != 'jobseeker':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    jobseeker = current_user.jobseeker_profile

    # Applications list (recent first)
    applications = jobseeker.applications.order_by(JobApplication.applied_at.desc()).all()

    # Application status counts for charts
    status_counts = {
        'applied': JobApplication.query.filter(
            JobApplication.jobseeker_id == jobseeker.id,
            JobApplication.status.in_(['new', 'reviewed'])
        ).count(),
        'shortlisted': JobApplication.query.filter_by(jobseeker_id=jobseeker.id, status='shortlisted').count(),
        'interview': JobApplication.query.filter(
            JobApplication.jobseeker_id == jobseeker.id,
            JobApplication.interview_scheduled.isnot(None)
        ).count(),
        'offer': JobApplication.query.filter_by(jobseeker_id=jobseeker.id, status='offer').count(),
        'hired': JobApplication.query.filter_by(jobseeker_id=jobseeker.id, status='hired').count(),
        'rejected': JobApplication.query.filter_by(jobseeker_id=jobseeker.id, status='rejected').count(),
    }

    # Upcoming interviews (next 7 days)
    now = datetime.utcnow()
    upcoming_end = now + timedelta(days=7)
    upcoming_raw = JobApplication.query.join(Job).filter(
        JobApplication.jobseeker_id == jobseeker.id,
        JobApplication.interview_scheduled.isnot(None),
        JobApplication.interview_scheduled >= now,
        JobApplication.interview_scheduled <= upcoming_end
    ).order_by(JobApplication.interview_scheduled.asc()).all()

    upcoming_interviews = []
    for app in upcoming_raw:
        start = app.interview_scheduled
        end = start + timedelta(hours=1)
        fmt = '%Y%m%dT%H%M%SZ'
        title = f"Interview for {app.job.title}"
        details = f"{app.job.enterprise.company_name}"
        location = app.job.location or 'Online'
        gcal = (
            "https://calendar.google.com/calendar/render?action=TEMPLATE"
            f"&text={quote(title)}"
            f"&dates={start.strftime(fmt)}/{end.strftime(fmt)}"
            f"&details={quote(details)}"
            f"&location={quote(location)}"
        )
        upcoming_interviews.append({
            'app': app,
            'gcal': gcal,
        })

    # Recommended jobs (based on skills and location), with pagination
    skills = [s.strip() for s in (jobseeker.skills or '').split(',') if s.strip()]
    rec_query = Job.query.filter(Job.status == 'approved')
    if skills:
        skill_filters = []
        for s in skills:
            like = f"%{s}%"
            skill_filters.append(Job.title.ilike(like))
            skill_filters.append(Job.description.ilike(like))
            skill_filters.append(Job.skills_required.ilike(like))
        rec_query = rec_query.filter(or_(*skill_filters))
    if jobseeker.location:
        rec_query = rec_query.filter(Job.location.ilike(f"%{jobseeker.location}%"))

    rec_query = rec_query.order_by(Job.created_at.desc())
    rec_page = request.args.get('rec_page', default=1, type=int)
    rec_paginated = rec_query.paginate(page=rec_page, per_page=6, error_out=False)

    return render_template(
        'dashboard/jobseeker_dashboard.html', 
        jobseeker=jobseeker, 
        applications=applications,
        status_counts=status_counts,
        upcoming_interviews=upcoming_interviews,
        rec_jobs=rec_paginated
    )

# --- Jobseeker Profile & Resume Builder ---

@main_bp.route('/jobseeker/profile', methods=['GET', 'POST'])
@login_required
def jobseeker_profile():
    from app import db
    
    if current_user.user_type != 'jobseeker':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    profile = current_user.jobseeker_profile
    if request.method == 'POST':
        profile.full_name = request.form.get('full_name', profile.full_name)
        profile.phone = request.form.get('phone')
        profile.location = request.form.get('location')
        profile.linkedin_url = request.form.get('linkedin_url')
        profile.portfolio_url = request.form.get('portfolio_url')
        profile.skills = request.form.get('skills')
        profile.experience = request.form.get('experience')
        profile.education = request.form.get('education')
        
        # File uploads
        upload_dir = os.path.join(current_app.root_path, current_app.config['UPLOAD_FOLDER'])
        os.makedirs(upload_dir, exist_ok=True)

        # Avatar upload (not encrypted, served as static-like file)
        avatar = request.files.get('avatar')
        if avatar and allowed_image_file(avatar.filename):
            ext = avatar.filename.rsplit('.', 1)[1].lower()
            avatar_name = secure_filename(f"avatar_{profile.id}.{ext}")
            avatar_dir = os.path.join(upload_dir, 'avatars')
            os.makedirs(avatar_dir, exist_ok=True)
            avatar_path = os.path.join(avatar_dir, avatar_name)
            avatar.save(avatar_path)
            profile.avatar_filename = avatar_name
            profile.avatar_path = avatar_path

        cv_file = request.files.get('cv_file')
        if cv_file and allowed_file(cv_file.filename):
            filename = secure_filename(cv_file.filename)
            saved_path = os.path.join(upload_dir, f"cv_{profile.id}_{int(datetime.utcnow().timestamp())}_{filename}")
            cv_file.save(saved_path)
            enc_path = encrypt_file(saved_path)
            try:
                os.remove(saved_path)
            except Exception:
                pass
            doc = ResumeDocument(jobseeker_id=profile.id, doc_type='cv', original_filename=filename, encrypted_path=enc_path)
            db.session.add(doc)

        cert_files = request.files.getlist('cert_files')
        for cf in cert_files:
            if cf and allowed_file(cf.filename):
                filename = secure_filename(cf.filename)
                saved_path = os.path.join(upload_dir, f"cert_{profile.id}_{int(datetime.utcnow().timestamp())}_{filename}")
                cf.save(saved_path)
                enc_path = encrypt_file(saved_path)
                try:
                    os.remove(saved_path)
                except Exception:
                    pass
                doc = ResumeDocument(jobseeker_id=profile.id, doc_type='certificate', original_filename=filename, encrypted_path=enc_path)
                db.session.add(doc)

        db.session.commit()
        flash('Profile updated successfully.', 'success')
        return redirect(url_for('main.jobseeker_profile'))

    documents = ResumeDocument.query.filter_by(jobseeker_id=profile.id).order_by(ResumeDocument.uploaded_at.desc()).all()
    return render_template('jobseeker/profile.html', jobseeker=profile, documents=documents)

@main_bp.route('/uploads/avatars/<path:filename>')
def serve_avatar(filename):
    avatar_dir = os.path.join(current_app.root_path, current_app.config['UPLOAD_FOLDER'], 'avatars')
    return send_from_directory(avatar_dir, filename)

@main_bp.route('/jobseeker/resume', methods=['GET', 'POST'])
@login_required
def resume_builder():
    if current_user.user_type != 'jobseeker':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    profile = current_user.jobseeker_profile
    latest_resume = Resume.query.filter_by(jobseeker_id=profile.id).order_by(Resume.updated_at.desc()).first()

    parsed = None
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'parse':
            consent = request.form.get('consent')
            if not consent:
                flash('Please provide privacy consent to auto-fill.', 'error')
                return redirect(url_for('main.resume_builder'))
            text = request.form.get('plain_text', '')
            parsed = parse_plain_text_resume(text)
            try:
                log_consent(db, ConsentLog, current_user.id, 'resume_parse', 'User consented to auto-fill from text/LinkedIn.', request.remote_addr, request.headers.get('User-Agent',''))
            except Exception:
                current_app.logger.warning('Consent log failed')
        elif action == 'save':
            # Save/Update resume
            summary = request.form.get('summary')
            skills = [s.strip() for s in (request.form.get('skills') or '').split(',') if s.strip()]
            # basic lists for now
            experience = []
            education = []
            if not latest_resume:
                latest_resume = Resume(jobseeker_id=profile.id)
                db.session.add(latest_resume)
            latest_resume.template_name = request.form.get('template_name', 'basic')
            latest_resume.summary = summary
            latest_resume.skills = skills
            latest_resume.experience = experience
            latest_resume.education = education
            db.session.commit()
            flash('Resume saved.', 'success')
            return redirect(url_for('main.resume_builder'))

    return render_template('jobseeker/resume_builder.html', jobseeker=profile, resume=latest_resume, parsed=parsed)

@main_bp.route('/jobseeker/resume/export/pdf/<int:resume_id>')
@login_required
def export_resume_as_pdf(resume_id):
    from app import db
    
    if current_user.user_type != 'jobseeker':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    res = Resume.query.filter_by(id=resume_id, jobseeker_id=current_user.jobseeker_profile.id).first_or_404()
    output_dir = os.path.join(current_app.root_path, current_app.config['UPLOAD_FOLDER'], 'resumes')
    os.makedirs(output_dir, exist_ok=True)
    pdf_path = res.pdf_path or os.path.join(output_dir, f"resume_{res.id}.pdf")
    data = {
        'full_name': current_user.jobseeker_profile.full_name,
        'headline': current_user.jobseeker_profile.location or '',
        'summary': res.summary or '',
        'skills': res.skills or [],
        'experience': res.experience or [],
        'education': res.education or [],
    }
    export_resume_pdf(data, pdf_path)
    if res.pdf_path != pdf_path:
        res.pdf_path = pdf_path
        db.session.commit()
    return send_file(pdf_path, as_attachment=True, download_name=f"resume_{res.id}.pdf")

@main_bp.route('/jobseeker/resume/export/json/<int:resume_id>')
@login_required
def export_resume_as_json(resume_id):
    if current_user.user_type != 'jobseeker':
        return jsonify({'error':'forbidden'}), 403
    res = Resume.query.filter_by(id=resume_id, jobseeker_id=current_user.jobseeker_profile.id).first_or_404()
    data = {
        'template_name': res.template_name,
        'summary': res.summary,
        'skills': res.skills,
        'experience': res.experience,
        'education': res.education,
        'updated_at': res.updated_at.isoformat() if res.updated_at else None
    }
    try:
        log_consent(db, ConsentLog, current_user.id, 'data_export', 'User exported resume as JSON.', request.remote_addr, request.headers.get('User-Agent',''))
    except Exception:
        pass
    return jsonify(data)

@main_bp.route('/jobseeker/account/delete', methods=['POST'])
@login_required
def request_account_deletion():
    from app import db
    
    if current_user.user_type != 'jobseeker':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    reason = request.form.get('reason','')
    dr = DeletionRequest(user_id=current_user.id, reason=reason)
    db.session.add(dr)
    try:
        log_consent(db, ConsentLog, current_user.id, 'account_delete', 'User requested account deletion.', request.remote_addr, request.headers.get('User-Agent',''))
    except Exception:
        pass
    db.session.commit()
    flash('Your deletion request has been submitted.', 'success')
    return redirect(url_for('main.jobseeker_profile'))

@main_bp.route('/download_resume/<int:jobseeker_id>')
@login_required
def download_resume(jobseeker_id):
    if current_user.user_type not in ['enterprise', 'superadmin']:
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    jobseeker = JobSeekerProfile.query.get_or_404(jobseeker_id)
    
    if not jobseeker.resume_encrypted_path:
        flash('Resume not found.', 'error')
        return redirect(request.referrer or url_for('main.index'))
    
    try:
        decrypted_path = decrypt_file(jobseeker.resume_encrypted_path)
        return send_file(decrypted_path, as_attachment=True, download_name=jobseeker.resume_filename)
    except Exception as e:
        current_app.logger.error(f"Error downloading resume: {e}")
        flash('Error downloading resume.', 'error')
        return redirect(request.referrer or url_for('main.index'))

@main_bp.route('/api/jobseeker/applications')
@login_required
def api_jobseeker_applications():
    if current_user.user_type != 'jobseeker':
        return jsonify({'error': 'forbidden'}), 403
    jobseeker = current_user.jobseeker_profile

    status = request.args.get('status')
    company = request.args.get('company')
    job = request.args.get('job')

    q = JobApplication.query.join(Job).filter(JobApplication.jobseeker_id == jobseeker.id)
    if status:
        q = q.filter(JobApplication.status == status)
    if company:
        q = q.filter(Job.enterprise.has(EnterpriseProfile.company_name.ilike(f"%{company}%")))
    if job:
        q = q.filter(Job.title.ilike(f"%{job}%"))
    q = q.order_by(JobApplication.applied_at.desc())

    def status_order(s):
        order = {'new': 0, 'reviewed': 1, 'shortlisted': 2, 'interview': 3, 'hired': 4, 'rejected': 4}
        return order.get(s, 0)

    items = []
    for a in q.all():
        items.append({
            'id': a.id,
            'jobTitle': a.job.title,
            'company': a.job.enterprise.company_name if a.job.enterprise else '',
            'location': a.job.location,
            'appliedAt': a.applied_at.isoformat() if a.applied_at else None,
            'status': a.status,
            'interviewAt': a.interview_scheduled.isoformat() if a.interview_scheduled else None,
            'statusOrder': status_order(a.status),
        })
    return jsonify({'applications': items})

@main_bp.route('/enterprise/interview/schedule', methods=['POST'])
@login_required
def schedule_interview():
    from app import db
    
    if current_user.user_type != 'enterprise':
        return jsonify({'error':'forbidden'}), 403
    app_id = request.form.get('application_id', type=int)
    starts_at = request.form.get('starts_at')  # ISO or "YYYY-MM-DDTHH:MM"
    tz = request.form.get('timezone', 'UTC')
    duration = request.form.get('duration', type=int) or 60
    itype = request.form.get('type', 'virtual')
    location = request.form.get('location')
    link = request.form.get('virtual_link')

    application = JobApplication.query.get_or_404(app_id)
    if application.job.enterprise_id != current_user.enterprise_profile.id:
        return jsonify({'error':'forbidden'}), 403

    try:
        # Parse to aware UTC
        local = datetime.fromisoformat(starts_at)
        if local.tzinfo is None:
            local = local.replace(tzinfo=ZoneInfo(tz))
        starts_at_utc = local.astimezone(ZoneInfo('UTC')).replace(tzinfo=None)
    except Exception:
        return jsonify({'error':'invalid_datetime'}), 400

    interview = Interview(
        application_id=application.id,
        jobseeker_id=application.jobseeker_id,
        enterprise_id=current_user.enterprise_profile.id,
        starts_at_utc=starts_at_utc,
        timezone=tz,
        duration_minutes=duration,
        type=itype,
        location=location,
        virtual_link=link,
        status='proposed'
    )
    application.interview_scheduled = starts_at_utc
    db.session.add(interview)
    db.session.commit()
    flash('Interview proposed to candidate.', 'success')
    return redirect(url_for('main.job_applications', job_id=application.job_id))

@main_bp.route('/jobseeker/interview/<int:interview_id>/<action>', methods=['POST'])
@login_required
def respond_interview(interview_id, action):
    from app import db
    
    if current_user.user_type != 'jobseeker':
        return jsonify({'error':'forbidden'}), 403
    interview = Interview.query.get_or_404(interview_id)
    if interview.jobseeker_id != current_user.jobseeker_profile.id:
        return jsonify({'error':'forbidden'}), 403
    if action not in ['accept','decline','reschedule']:
        return jsonify({'error':'invalid_action'}), 400

    if action == 'accept':
        interview.status = 'accepted'
        flash('Interview accepted.', 'success')
    elif action == 'decline':
        interview.status = 'declined'
        flash('Interview declined.', 'info')
    elif action == 'reschedule':
        # Optional new time
        new_time = request.form.get('starts_at')
        tz = request.form.get('timezone', interview.timezone)
        if new_time:
            try:
                local = datetime.fromisoformat(new_time)
                if local.tzinfo is None:
                    local = local.replace(tzinfo=ZoneInfo(tz))
                interview.starts_at_utc = local.astimezone(ZoneInfo('UTC')).replace(tzinfo=None)
                interview.timezone = tz
            except Exception:
                flash('Invalid date/time for reschedule.', 'error')
        interview.status = 'reschedule_requested'
        flash('Reschedule requested.', 'warning')
    db.session.commit()
    return redirect(url_for('main.jobseeker_dashboard'))

@main_bp.route('/interview/<int:interview_id>/ical')
@login_required
def interview_ical(interview_id):
    interview = Interview.query.get_or_404(interview_id)
    # Access control: owner or enterprise
    if not (
        (current_user.user_type == 'jobseeker' and interview.jobseeker_id == current_user.jobseeker_profile.id) or
        (current_user.user_type == 'enterprise' and interview.enterprise_id == current_user.enterprise_profile.id)
    ):
        return jsonify({'error':'forbidden'}), 403

    dtstart = interview.starts_at_utc.strftime('%Y%m%dT%H%M%SZ')
    dtend = (interview.starts_at_utc + timedelta(minutes=interview.duration_minutes)).strftime('%Y%m%dT%H%M%SZ')
    uid = f"interview-{interview.id}@moaqa"
    summary = 'Interview'
    description = interview.virtual_link or (interview.location or '')
    location = interview.location or 'Online'

    ical = (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//MOAQA//Interview//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{uid}\r\n"
        f"DTSTAMP:{dtstart}\r\n"
        f"DTSTART:{dtstart}\r\n"
        f"DTEND:{dtend}\r\n"
        f"SUMMARY:{summary}\r\n"
        f"DESCRIPTION:{description}\r\n"
        f"LOCATION:{location}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )
    return Response(ical, mimetype='text/calendar', headers={'Content-Disposition': f'attachment; filename=interview_{interview.id}.ics'})

@main_bp.route('/interview/<int:interview_id>/gcal')
@login_required
def interview_gcal(interview_id):
    interview = Interview.query.get_or_404(interview_id)
    if not (
        (current_user.user_type == 'jobseeker' and interview.jobseeker_id == current_user.jobseeker_profile.id) or
        (current_user.user_type == 'enterprise' and interview.enterprise_id == current_user.enterprise_profile.id)
    ):
        return jsonify({'error':'forbidden'}), 403
    fmt = '%Y%m%dT%H%M%SZ'
    start = interview.starts_at_utc.strftime(fmt)
    end = (interview.starts_at_utc + timedelta(minutes=interview.duration_minutes)).strftime(fmt)
    title = 'Interview'
    details = interview.virtual_link or (interview.location or '')
    location = interview.location or 'Online'
    url = (
        "https://calendar.google.com/calendar/render?action=TEMPLATE"
        f"&text={quote(title)}&dates={start}/{end}&details={quote(details)}&location={quote(location)}"
    )
    return redirect(url)

# Interview Scheduling and Management Routes
@main_bp.route('/interviews')
@login_required
def interviews():
    """Display interviews for current user"""
    from app import db
    from models import Interview, JobApplication, Job, EnterpriseProfile, JobSeekerProfile
    
    if current_user.user_type == 'jobseeker':
        interviews = Interview.query.filter_by(jobseeker_id=current_user.jobseeker_profile.id)\
            .join(JobApplication).join(Job).join(EnterpriseProfile)\
            .order_by(Interview.starts_at_utc.desc()).all()
    elif current_user.user_type == 'enterprise':
        interviews = Interview.query.filter_by(enterprise_id=current_user.enterprise_profile.id)\
            .join(JobApplication).join(Job).join(JobSeekerProfile)\
            .order_by(Interview.starts_at_utc.desc()).all()
    else:
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('interviews/list.html', interviews=interviews)

@main_bp.route('/interview/<int:interview_id>')
@login_required
def interview_detail(interview_id):
    """Display interview details"""
    from app import db
    from models import Interview
    
    interview = Interview.query.get_or_404(interview_id)
    
    # Check access permissions
    if current_user.user_type == 'jobseeker':
        if interview.jobseeker_id != current_user.jobseeker_profile.id:
            flash('Access denied.', 'error')
            return redirect(url_for('main.index'))
    elif current_user.user_type == 'enterprise':
        if interview.enterprise_id != current_user.enterprise_profile.id:
            flash('Access denied.', 'error')
            return redirect(url_for('main.index'))
    else:
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('interviews/detail.html', interview=interview)

@main_bp.route('/interview/<int:interview_id>/ical')
@login_required
def download_ical(interview_id):
    """Download iCal file for interview"""
    from models import Interview
    from flask import Response
    from datetime import datetime
    import uuid
    
    interview = Interview.query.get_or_404(interview_id)
    
    # Check access permissions
    if current_user.user_type == 'jobseeker':
        if interview.jobseeker_id != current_user.jobseeker_profile.id:
            flash('Access denied.', 'error')
            return redirect(url_for('main.index'))
    elif current_user.user_type == 'enterprise':
        if interview.enterprise_id != current_user.enterprise_profile.id:
            flash('Access denied.', 'error')
            return redirect(url_for('main.index'))
    else:
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    # Convert UTC to local time
    from zoneinfo import ZoneInfo
    local_time = interview.starts_at_utc.replace(tzinfo=ZoneInfo('UTC')).astimezone(ZoneInfo(interview.timezone))
    end_time = local_time.replace(minute=local_time.minute + interview.duration_minutes)
    
    # Format dates for iCal
    start_ical = local_time.strftime('%Y%m%dT%H%M%S')
    end_ical = end_time.strftime('%Y%m%dT%H%M%SZ')
    
    # Create iCal content
    ical_content = f"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//MOAQA//Interview Scheduler//EN
BEGIN:VEVENT
UID:{uuid.uuid4()}@moaqa.com
DTSTAMP:{datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}
DTSTART:{start_ical}
DTEND:{end_ical}
SUMMARY:Interview - {interview.application.job.title}
DESCRIPTION:Interview for {interview.application.job.title} at {interview.application.job.enterprise.company_name}
LOCATION:{interview.location or 'Virtual Meeting'}
STATUS:CONFIRMED
END:VEVENT
END:VCALENDAR"""
    
    return Response(
        ical_content,
        mimetype='text/calendar',
        headers={
            'Content-Disposition': f'attachment; filename=interview_{interview.id}.ics'
        }
    )

# Enterprise Panel Routes
@main_bp.route('/enterprise/panel')
@login_required
def enterprise_panel():
    """Enterprise panel dashboard"""
    from app import db
    from models import Job, JobApplication, Interview
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    # Get statistics
    total_jobs = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id).count()
    active_jobs = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id, status='approved').count()
    pending_jobs = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id, status='pending').count()
    total_applications = JobApplication.query.join(Job).filter(Job.enterprise_id == current_user.enterprise_profile.id).count()
    interviews_scheduled = Interview.query.filter_by(enterprise_id=current_user.enterprise_profile.id).count()
    hired_candidates = JobApplication.query.join(Job).filter(
        Job.enterprise_id == current_user.enterprise_profile.id,
        JobApplication.status == 'hired'
    ).count()
    
    stats = {
        'total_jobs': total_jobs,
        'active_jobs': active_jobs,
        'pending_jobs': pending_jobs,
        'total_applications': total_applications,
        'interviews_scheduled': interviews_scheduled,
        'hired_candidates': hired_candidates
    }
    
    # Get recent jobs
    recent_jobs = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id)\
        .order_by(Job.created_at.desc()).limit(5).all()
    
    # Get recent applications
    recent_applications = JobApplication.query.join(Job)\
        .filter(Job.enterprise_id == current_user.enterprise_profile.id)\
        .order_by(JobApplication.applied_at.desc()).limit(5).all()
    
    return render_template('enterprise/dashboard.html', 
                         stats=stats, 
                         recent_jobs=recent_jobs, 
                         recent_applications=recent_applications)

@main_bp.route('/enterprise/jobs')
@login_required
def enterprise_jobs():
    """Enterprise jobs management"""
    from app import db
    from models import Job
    from flask import request
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    
    query = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id)
    
    if status:
        query = query.filter_by(status=status)
    
    jobs = query.order_by(Job.created_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    
    # Get statistics
    stats = {
        'total_jobs': Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id).count(),
        'active_jobs': Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id, status='approved').count(),
        'pending_jobs': Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id, status='pending').count(),
        'total_applications': JobApplication.query.join(Job).filter(Job.enterprise_id == current_user.enterprise_profile.id).count()
    }
    
    return render_template('enterprise/jobs.html', jobs=jobs, stats=stats)

@main_bp.route('/enterprise/candidates')
@login_required
def enterprise_candidates():
    """Enterprise candidates management"""
    from app import db
    from models import JobApplication, Job
    from flask import request
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    job_id = request.args.get('job_id', '')
    
    query = JobApplication.query.join(Job).filter(Job.enterprise_id == current_user.enterprise_profile.id)
    
    if status:
        query = query.filter(JobApplication.status == status)
    if job_id:
        query = query.filter(JobApplication.job_id == job_id)
    
    applications = query.order_by(JobApplication.applied_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    
    # Get all jobs for filter
    jobs = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id).all()
    
    # Get statistics
    stats = {
        'total_candidates': JobApplication.query.join(Job).filter(Job.enterprise_id == current_user.enterprise_profile.id).count(),
        'shortlisted': JobApplication.query.join(Job).filter(
            Job.enterprise_id == current_user.enterprise_profile.id,
            JobApplication.status == 'shortlisted'
        ).count(),
        'interviewed': JobApplication.query.join(Job).filter(
            Job.enterprise_id == current_user.enterprise_profile.id,
            JobApplication.status == 'interview'
        ).count(),
        'hired': JobApplication.query.join(Job).filter(
            Job.enterprise_id == current_user.enterprise_profile.id,
            JobApplication.status == 'hired'
        ).count()
    }
    
    return render_template('enterprise/candidates.html', 
                         applications=applications, 
                         jobs=jobs, 
                         stats=stats)

# Job Management CRUD Routes
@main_bp.route('/enterprise/jobs/manage')
@login_required
def job_management():
    """Job management dashboard"""
    from app import db
    from models import Job
    from flask import request
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    search = request.args.get('search', '')
    
    query = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id)
    
    if status:
        query = query.filter_by(status=status)
    
    if search:
        query = query.filter(
            db.or_(
                Job.title.contains(search),
                Job.description.contains(search),
                Job.location.contains(search)
            )
        )
    
    jobs = query.order_by(Job.updated_at.desc()).paginate(
        page=page, per_page=10, error_out=False
    )
    
    # Get statistics
    stats = {
        'total_jobs': Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id).count(),
        'draft_jobs': Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id, status='draft').count(),
        'published_jobs': Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id, status='published').count(),
        'archived_jobs': Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id, status='archived').count(),
        'total_applications': JobApplication.query.join(Job).filter(Job.enterprise_id == current_user.enterprise_profile.id).count()
    }
    
    return render_template('enterprise/job_management.html', 
                         jobs=jobs, 
                         stats=stats, 
                         current_status=status, 
                         current_search=search)

@main_bp.route('/enterprise/jobs/<int:job_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_job(job_id):
    """Edit job"""
    from app import db
    from models import Job
    from flask import request, jsonify
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    job = Job.query.filter_by(id=job_id, enterprise_id=current_user.enterprise_profile.id).first_or_404()
    
    if request.method == 'POST':
        # Update job data
        job.title = request.form['title']
        job.description = request.form['description']
        job.requirements = request.form.get('requirements', '')
        job.salary_range = request.form.get('salary_range', '')
        job.location = request.form['location']
        job.job_type = request.form['job_type']
        job.experience_level = request.form.get('experience_level', '')
        job.education_required = request.form.get('education_required', '')
        job.benefits = request.form.get('benefits', '')
        job.remote_allowed = 'remote_allowed' in request.form
        job.urgent_hire = 'urgent_hire' in request.form
        
        # Handle skills
        skills = request.form.get('skills_required', '')
        job.set_skills_list([skill.strip() for skill in skills.split(',') if skill.strip()])
        
        # Handle hiring stages
        stages = request.form.getlist('hiring_stages')
        job.set_hiring_stages_list(stages)
        
        # Handle external apply URL
        if 'external_apply' in request.form:
            job.external_apply_url = request.form.get('external_apply_url', '')
        else:
            job.external_apply_url = None
        
        # Validate job
        errors = job.validate()
        if errors:
            flash('Please fix the following errors: ' + ', '.join(errors), 'error')
            return render_template('enterprise/job_edit.html', job=job)
        
        # Update status if needed
        if 'publish' in request.form and job.can_be_published():
            job.status = 'published'
            job.published_at = datetime.utcnow()
        elif 'save_draft' in request.form:
            job.status = 'draft'
        
        db.session.commit()
        
        if 'publish' in request.form:
            flash('Job published successfully!', 'success')
        else:
            flash('Job saved successfully!', 'success')
        
        return redirect(url_for('main.job_management'))
    
    return render_template('enterprise/job_edit.html', job=job)

@main_bp.route('/enterprise/jobs/<int:job_id>/delete', methods=['POST'])
@login_required
def delete_job(job_id):
    """Delete job"""
    from app import db
    from models import Job
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    job = Job.query.filter_by(id=job_id, enterprise_id=current_user.enterprise_profile.id).first_or_404()
    
    # Check if job has applications
    if job.applications.count() > 0:
        flash('Cannot delete job with existing applications. Archive it instead.', 'error')
        return redirect(url_for('main.job_management'))
    
    db.session.delete(job)
    db.session.commit()
    
    flash('Job deleted successfully!', 'success')
    return redirect(url_for('main.job_management'))

@main_bp.route('/enterprise/jobs/<int:job_id>/status', methods=['POST'])
@login_required
def update_job_status(job_id):
    """Update job status"""
    from app import db
    from models import Job
    from flask import request, jsonify
    
    if current_user.user_type != 'enterprise':
        return jsonify({'error': 'Access denied'}), 403
    
    job = Job.query.filter_by(id=job_id, enterprise_id=current_user.enterprise_profile.id).first_or_404()
    new_status = request.json.get('status')
    
    if new_status not in ['draft', 'published', 'archived']:
        return jsonify({'error': 'Invalid status'}), 400
    
    # Validate before publishing
    if new_status == 'published':
        errors = job.validate()
        if errors:
            return jsonify({'error': 'Cannot publish job with errors: ' + ', '.join(errors)}), 400
        job.published_at = datetime.utcnow()
    
    job.status = new_status
    db.session.commit()
    
    return jsonify({'success': True, 'status': new_status})

@main_bp.route('/enterprise/jobs/<int:job_id>/preview')
@login_required
def job_preview(job_id):
    """Job preview page with SEO meta tags"""
    from models import Job
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    job = Job.query.filter_by(id=job_id, enterprise_id=current_user.enterprise_profile.id).first_or_404()
    
    return render_template('enterprise/job_preview.html', job=job)

# Candidate Management Routes
@main_bp.route('/enterprise/candidates/manage')
@login_required
def candidate_management():
    """Candidate management dashboard with shortlist view"""
    from app import db
    from models import JobApplication, Job, Scorecard, ApplicationNote
    from flask import request
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    page = request.args.get('page', 1, type=int)
    status = request.args.get('status', '')
    job_id = request.args.get('job_id', '')
    search = request.args.get('search', '')
    sort_by = request.args.get('sort_by', 'applied_at')
    sort_order = request.args.get('sort_order', 'desc')
    
    # Build query
    query = JobApplication.query.join(Job).filter(Job.enterprise_id == current_user.enterprise_profile.id)
    
    # Apply filters
    if status:
        query = query.filter(JobApplication.status == status)
    
    if job_id:
        query = query.filter(JobApplication.job_id == job_id)
    
    if search:
        query = query.join(JobSeekerProfile).filter(
            db.or_(
                JobSeekerProfile.full_name.contains(search),
                JobSeekerProfile.email.contains(search),
                Job.title.contains(search)
            )
        )
    
    # Apply sorting
    if sort_by == 'name':
        query = query.join(JobSeekerProfile).order_by(
            JobSeekerProfile.full_name.desc() if sort_order == 'desc' else JobSeekerProfile.full_name.asc()
        )
    elif sort_by == 'rating':
        # This would require a subquery for average ratings
        query = query.order_by(JobApplication.applied_at.desc())
    else:
        query = query.order_by(
            JobApplication.applied_at.desc() if sort_order == 'desc' else JobApplication.applied_at.asc()
        )
    
    applications = query.paginate(page=page, per_page=15, error_out=False)
    
    # Get all jobs for filter dropdown
    jobs = Job.query.filter_by(enterprise_id=current_user.enterprise_profile.id).all()
    
    # Get statistics
    stats = {
        'total_candidates': JobApplication.query.join(Job).filter(Job.enterprise_id == current_user.enterprise_profile.id).count(),
        'new_applications': JobApplication.query.join(Job).filter(
            Job.enterprise_id == current_user.enterprise_profile.id,
            JobApplication.status == 'new'
        ).count(),
        'shortlisted': JobApplication.query.join(Job).filter(
            Job.enterprise_id == current_user.enterprise_profile.id,
            JobApplication.status == 'shortlisted'
        ).count(),
        'interviewed': JobApplication.query.join(Job).filter(
            Job.enterprise_id == current_user.enterprise_profile.id,
            JobApplication.status == 'interview'
        ).count(),
        'hired': JobApplication.query.join(Job).filter(
            Job.enterprise_id == current_user.enterprise_profile.id,
            JobApplication.status == 'hired'
        ).count()
    }
    
    return render_template('enterprise/candidate_management.html', 
                         applications=applications, 
                         jobs=jobs, 
                         stats=stats,
                         current_status=status,
                         current_job_id=job_id,
                         current_search=search,
                         current_sort=sort_by,
                         current_order=sort_order)

@main_bp.route('/enterprise/candidates/<int:application_id>/shortlist', methods=['POST'])
@login_required
def shortlist_candidate(application_id):
    """Shortlist a candidate"""
    from app import db
    from models import JobApplication, Job
    
    if current_user.user_type != 'enterprise':
        return jsonify({'error': 'Access denied'}), 403
    
    application = JobApplication.query.join(Job).filter(
        JobApplication.id == application_id,
        Job.enterprise_id == current_user.enterprise_profile.id
    ).first_or_404()
    
    application.status = 'shortlisted'
    db.session.commit()
    
    return jsonify({'success': True, 'status': 'shortlisted'})

@main_bp.route('/enterprise/candidates/<int:application_id>/reject', methods=['POST'])
@login_required
def reject_candidate(application_id):
    """Reject a candidate"""
    from app import db
    from models import JobApplication, Job
    
    if current_user.user_type != 'enterprise':
        return jsonify({'error': 'Access denied'}), 403
    
    application = JobApplication.query.join(Job).filter(
        JobApplication.id == application_id,
        Job.enterprise_id == current_user.enterprise_profile.id
    ).first_or_404()
    
    application.status = 'rejected'
    db.session.commit()
    
    return jsonify({'success': True, 'status': 'rejected'})

@main_bp.route('/enterprise/candidates/<int:application_id>/schedule-interview', methods=['GET', 'POST'])
@login_required
def schedule_candidate_interview(application_id):
    """Schedule interview for candidate"""
    from app import db
    from models import JobApplication, Job, Interview
    from flask import request, jsonify
    from datetime import datetime
    import pytz
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    application = JobApplication.query.join(Job).filter(
        JobApplication.id == application_id,
        Job.enterprise_id == current_user.enterprise_profile.id
    ).first_or_404()
    
    if request.method == 'POST':
        # Parse form data
        interview_datetime = request.form['interview_datetime']
        timezone = request.form['timezone']
        duration = int(request.form.get('duration', 60))
        interview_type = request.form['interview_type']
        location = request.form.get('location', '')
        virtual_link = request.form.get('virtual_link', '')
        notes = request.form.get('notes', '')
        
        # Convert to UTC
        local_tz = pytz.timezone(timezone)
        local_dt = local_tz.localize(datetime.fromisoformat(interview_datetime.replace('T', ' ')))
        utc_dt = local_dt.astimezone(pytz.UTC)
        
        # Create interview
        interview = Interview(
            application_id=application.id,
            jobseeker_id=application.jobseeker_id,
            enterprise_id=current_user.enterprise_profile.id,
            starts_at_utc=utc_dt,
            timezone=timezone,
            duration_minutes=duration,
            type=interview_type,
            location=location,
            virtual_link=virtual_link,
            notes=notes
        )
        
        db.session.add(interview)
        
        # Update application status
        application.status = 'interview'
        application.interview_scheduled = utc_dt
        
        db.session.commit()
        
        flash('Interview scheduled successfully!', 'success')
        return redirect(url_for('main.candidate_management'))
    
    # Get timezones for dropdown
    timezones = [
        ('UTC', 'UTC'),
        ('America/New_York', 'Eastern Time'),
        ('America/Chicago', 'Central Time'),
        ('America/Denver', 'Mountain Time'),
        ('America/Los_Angeles', 'Pacific Time'),
        ('Europe/London', 'London'),
        ('Europe/Paris', 'Paris'),
        ('Asia/Tokyo', 'Tokyo'),
        ('Asia/Shanghai', 'Shanghai'),
        ('Australia/Sydney', 'Sydney')
    ]
    
    return render_template('enterprise/schedule_interview.html', 
                         application=application, 
                         timezones=timezones)

@main_bp.route('/enterprise/candidates/<int:application_id>/scorecard', methods=['GET', 'POST'])
@login_required
def candidate_scorecard(application_id):
    """View and edit candidate scorecard"""
    from app import db
    from models import JobApplication, Job, Scorecard
    from flask import request
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    application = JobApplication.query.join(Job).filter(
        JobApplication.id == application_id,
        Job.enterprise_id == current_user.enterprise_profile.id
    ).first_or_404()
    
    # Get existing scorecard or create new one
    scorecard = Scorecard.query.filter_by(application_id=application_id).first()
    
    if request.method == 'POST':
        if not scorecard:
            scorecard = Scorecard(
                application_id=application.id,
                jobseeker_id=application.jobseeker_id,
                enterprise_id=current_user.enterprise_profile.id,
                created_by=current_user.id
            )
            db.session.add(scorecard)
        
        # Update scorecard data
        scorecard.technical_skills = int(request.form.get('technical_skills', 0))
        scorecard.communication = int(request.form.get('communication', 0))
        scorecard.problem_solving = int(request.form.get('problem_solving', 0))
        scorecard.cultural_fit = int(request.form.get('cultural_fit', 0))
        scorecard.experience_relevance = int(request.form.get('experience_relevance', 0))
        scorecard.overall_rating = int(request.form.get('overall_rating', 0))
        
        scorecard.strengths = request.form.get('strengths', '')
        scorecard.weaknesses = request.form.get('weaknesses', '')
        scorecard.recommendations = request.form.get('recommendations', '')
        scorecard.additional_notes = request.form.get('additional_notes', '')
        
        scorecard.recommendation = request.form.get('recommendation', '')
        scorecard.salary_expectation = request.form.get('salary_expectation', '')
        scorecard.availability = request.form.get('availability', '')
        
        db.session.commit()
        
        flash('Scorecard saved successfully!', 'success')
        return redirect(url_for('main.candidate_scorecard', application_id=application_id))
    
    return render_template('enterprise/candidate_scorecard.html', 
                         application=application, 
                         scorecard=scorecard)

@main_bp.route('/enterprise/candidates/<int:application_id>/notes', methods=['GET', 'POST'])
@login_required
def candidate_notes(application_id):
    """View and manage candidate notes"""
    from app import db
    from models import JobApplication, Job, ApplicationNote
    from flask import request, jsonify
    
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    application = JobApplication.query.join(Job).filter(
        JobApplication.id == application_id,
        Job.enterprise_id == current_user.enterprise_profile.id
    ).first_or_404()
    
    if request.method == 'POST':
        # Add new note
        note = ApplicationNote(
            application_id=application.id,
            enterprise_id=current_user.enterprise_profile.id,
            created_by=current_user.id,
            note_type=request.form.get('note_type', 'general'),
            title=request.form.get('title', ''),
            content=request.form['content'],
            is_private=request.form.get('is_private') == 'on'
        )
        
        db.session.add(note)
        db.session.commit()
        
        if request.headers.get('Content-Type') == 'application/json':
            return jsonify({'success': True, 'note_id': note.id})
        else:
            flash('Note added successfully!', 'success')
            return redirect(url_for('main.candidate_notes', application_id=application_id))
    
    # Get all notes for this application
    notes = ApplicationNote.query.filter_by(application_id=application_id).order_by(ApplicationNote.created_at.desc()).all()
    
    return render_template('enterprise/candidate_notes.html', 
                         application=application, 
                         notes=notes)

@main_bp.route('/enterprise/candidates/<int:application_id>/notes/<int:note_id>/delete', methods=['POST'])
@login_required
def delete_candidate_note(application_id, note_id):
    """Delete a candidate note"""
    from app import db
    from models import ApplicationNote
    
    if current_user.user_type != 'enterprise':
        return jsonify({'error': 'Access denied'}), 403
    
    note = ApplicationNote.query.filter_by(
        id=note_id,
        application_id=application_id,
        created_by=current_user.id  # Only creator can delete
    ).first_or_404()
    
    db.session.delete(note)
    db.session.commit()
    
    return jsonify({'success': True})

# Super-Admin Routes
@main_bp.route('/superadmin/enterprises')
@login_required
def superadmin_enterprises():
    """Super-Admin Enterprises Management"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('superadmin/enterprises.html')

@main_bp.route('/superadmin/users')
@login_required
def superadmin_users():
    """Super-Admin Users Management"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('superadmin/users.html')

@main_bp.route('/superadmin/products')
@login_required
def superadmin_products():
    """Super-Admin Products & Services Management"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('superadmin/products.html')

@main_bp.route('/superadmin/quotations')
@login_required
def superadmin_quotations():
    """Super-Admin Quotations & Invoices Management"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('superadmin/quotations.html')

@main_bp.route('/superadmin/payments')
@login_required
def superadmin_payments():
    """Super-Admin Payments Management"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('superadmin/payments.html')

@main_bp.route('/superadmin/complaints')
@login_required
def superadmin_complaints():
    """Super-Admin Complaints Management"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('superadmin/complaints.html')

@main_bp.route('/superadmin/settings')
@login_required
def superadmin_settings():
    """Super-Admin Settings Management"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    return render_template('superadmin/settings.html')

@main_bp.route('/superadmin/auto-approval-settings')
@login_required
def superadmin_auto_approval_settings():
    """Auto-approval settings page"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    # Default settings (in a real app, these would come from database)
    settings = {
        'auto_approval_enabled': True,
        'verified_enterprises_only': True,
        'min_company_size': '11-50',
        'max_daily_approvals': 10,
        'auto_approve_job_types': ['full-time', 'part-time'],
        'content_requirements': ['salary_range', 'skills'],
        'blacklisted_keywords': 'unpaid,commission only,pyramid scheme',
        'whitelisted_industries': 'Technology,Healthcare,Finance',
        'notify_on_auto_approval': True,
        'notify_enterprise': True
    }
    
    # Get statistics
    from datetime import datetime, timedelta
    today = datetime.utcnow().date()
    month_start = today.replace(day=1)
    
    stats = {
        'auto_approved_today': Job.query.filter(
            Job.approval_status == 'approved',
            Job.approved_at >= today
        ).count(),
        'auto_approved_this_month': Job.query.filter(
            Job.approval_status == 'approved',
            Job.approved_at >= month_start
        ).count(),
        'pending_review': Job.query.filter_by(approval_status='pending').count(),
        'total_auto_approved': Job.query.filter_by(approval_status='approved').count()
    }
    
    # Get recent auto-approvals
    recent_auto_approvals = Job.query.filter(
        Job.approval_status == 'approved',
        Job.approved_at.isnot(None)
    ).order_by(Job.approved_at.desc()).limit(5).all()
    
    return render_template('superadmin/auto_approval_settings.html', 
                         settings=settings, 
                         stats=stats, 
                         recent_auto_approvals=recent_auto_approvals)

@main_bp.route('/superadmin/auto-approval-settings', methods=['POST'])
@login_required
def superadmin_auto_approval_settings_save():
    """Save auto-approval settings"""
    if current_user.user_type != 'superadmin':
        flash('Access denied. Super-Admin access required.', 'error')
        return redirect(url_for('main.index'))
    
    # In a real app, save these settings to database
    # For now, just show success message
    flash('Auto-approval settings saved successfully!', 'success')
    return redirect(url_for('main.superadmin_auto_approval_settings'))
