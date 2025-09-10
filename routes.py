import os
from flask import Blueprint, render_template, request, flash, redirect, url_for, current_app, send_file
from flask_login import login_required, current_user
from sqlalchemy import or_, and_
from app import db
from models import Job, JobApplication, EnterpriseProfile, JobSeekerProfile
from utils import allowed_file, encrypt_file, decrypt_file

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    # Get featured jobs (latest approved jobs)
    featured_jobs = Job.query.filter_by(status='approved').order_by(Job.created_at.desc()).limit(6).all()
    return render_template('index.html', featured_jobs=featured_jobs)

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
    if current_user.user_type != 'enterprise':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    if request.method == 'POST':
        job = Job(
            enterprise_id=current_user.enterprise_profile.id,
            title=request.form['title'],
            description=request.form['description'],
            requirements=request.form.get('requirements', ''),
            salary_range=request.form.get('salary_range', ''),
            location=request.form['location'],
            job_type=request.form['job_type'],
            skills_required=request.form.get('skills_required', ''),
            external_apply_url=request.form.get('external_apply_url', '')
        )
        
        db.session.add(job)
        db.session.commit()
        
        flash('Job posted successfully! It is now pending approval.', 'success')
        return redirect(url_for('main.enterprise_dashboard'))
    
    return render_template('enterprise/job_create.html')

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
    applications = jobseeker.applications.order_by(JobApplication.applied_at.desc()).all()
    
    return render_template('dashboard/jobseeker_dashboard.html', 
                         jobseeker=jobseeker, 
                         applications=applications)

@main_bp.route('/superadmin/dashboard')
@login_required
def superadmin_dashboard():
    if current_user.user_type != 'superadmin':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    pending_jobs = Job.query.filter_by(status='pending').order_by(Job.created_at.desc()).all()
    total_jobs = Job.query.count()
    total_enterprises = EnterpriseProfile.query.count()
    total_jobseekers = JobSeekerProfile.query.count()
    
    return render_template('dashboard/superadmin_dashboard.html',
                         pending_jobs=pending_jobs,
                         total_jobs=total_jobs,
                         total_enterprises=total_enterprises,
                         total_jobseekers=total_jobseekers)

@main_bp.route('/superadmin/jobs')
@login_required
def superadmin_jobs():
    if current_user.user_type != 'superadmin':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    status_filter = request.args.get('status', 'pending')
    jobs = Job.query.filter_by(status=status_filter).order_by(Job.created_at.desc()).all()
    
    return render_template('superadmin/job_approval.html', jobs=jobs, current_status=status_filter)

@main_bp.route('/superadmin/jobs/<int:job_id>/approve', methods=['POST'])
@login_required
def approve_job(job_id):
    if current_user.user_type != 'superadmin':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    job = Job.query.get_or_404(job_id)
    job.status = 'approved'
    db.session.commit()
    
    flash('Job approved successfully!', 'success')
    return redirect(url_for('main.superadmin_jobs'))

@main_bp.route('/superadmin/jobs/<int:job_id>/reject', methods=['POST'])
@login_required
def reject_job(job_id):
    if current_user.user_type != 'superadmin':
        flash('Access denied.', 'error')
        return redirect(url_for('main.index'))
    
    job = Job.query.get_or_404(job_id)
    job.status = 'rejected'
    job.rejection_reason = request.form.get('reason', '')
    db.session.commit()
    
    flash('Job rejected successfully!', 'success')
    return redirect(url_for('main.superadmin_jobs'))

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
