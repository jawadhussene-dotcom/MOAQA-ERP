from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass

# Create db instance here to avoid circular imports
db = SQLAlchemy(model_class=Base)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    user_type = db.Column(db.String(20), nullable=False)  # 'superadmin', 'enterprise', 'jobseeker'
    active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    @property
    def is_active(self):
        return self.active
    
    # One-to-one relationships
    enterprise_profile = db.relationship('EnterpriseProfile', backref='user', uselist=False, cascade='all, delete-orphan')
    jobseeker_profile = db.relationship('JobSeekerProfile', backref='user', uselist=False, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<User {self.username}>'

class EnterpriseProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    company_name = db.Column(db.String(200), nullable=False)
    contact_person = db.Column(db.String(100), nullable=False)
    industry = db.Column(db.String(100))
    address = db.Column(db.Text)  # Keep for backward compatibility
    phone = db.Column(db.String(20))
    company_size = db.Column(db.String(50))
    website = db.Column(db.String(200))
    description = db.Column(db.Text)
    is_verified = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Detailed address fields
    office_no = db.Column(db.String(100))
    building = db.Column(db.String(200))
    street = db.Column(db.String(200))
    city = db.Column(db.String(100))
    zip_code = db.Column(db.String(20))
    state = db.Column(db.String(100))
    country = db.Column(db.String(100))
    
    # Relationships
    jobs = db.relationship('Job', backref='enterprise', lazy='dynamic', cascade='all, delete-orphan')

class JobSeekerProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))
    skills = db.Column(db.Text)
    education = db.Column(db.Text)
    experience = db.Column(db.Text)
    resume_filename = db.Column(db.String(255))
    resume_encrypted_path = db.Column(db.String(500))
    location = db.Column(db.String(100))
    linkedin_url = db.Column(db.String(200))
    portfolio_url = db.Column(db.String(200))
    avatar_filename = db.Column(db.String(255))
    avatar_path = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    applications = db.relationship('JobApplication', backref='jobseeker', lazy='dynamic', cascade='all, delete-orphan')
    resumes = db.relationship('Resume', backref='jobseeker', lazy='dynamic', cascade='all, delete-orphan')
    documents = db.relationship('ResumeDocument', backref='jobseeker', lazy='dynamic', cascade='all, delete-orphan')

class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    enterprise_id = db.Column(db.Integer, db.ForeignKey('enterprise_profile.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    requirements = db.Column(db.Text)
    salary_range = db.Column(db.String(100))
    location = db.Column(db.String(100))
    job_type = db.Column(db.String(50))  # 'full-time', 'part-time', 'contract', 'remote', 'internship'
    skills_required = db.Column(db.Text)  # Comma-separated skills
    external_apply_url = db.Column(db.String(500))  # Optional third-party application URL
    status = db.Column(db.String(20), default='draft')  # 'draft', 'published', 'archived', 'pending', 'approved', 'rejected'
    approval_status = db.Column(db.String(20), default='pending')  # 'pending', 'approved', 'rejected'
    rejection_reason = db.Column(db.Text)
    approval_feedback = db.Column(db.Text)  # Admin feedback for approval/rejection
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)  # Super-admin who approved/rejected
    approved_at = db.Column(db.DateTime, nullable=True)
    hiring_stages = db.Column(db.Text)  # JSON string of hiring stages
    benefits = db.Column(db.Text)  # Job benefits and perks
    experience_level = db.Column(db.String(50))  # 'entry', 'mid', 'senior', 'executive'
    education_required = db.Column(db.String(100))  # Education requirements
    remote_allowed = db.Column(db.Boolean, default=False)
    urgent_hire = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    expires_at = db.Column(db.DateTime)
    published_at = db.Column(db.DateTime)  # When job was published
    
    # Relationships
    applications = db.relationship('JobApplication', backref='job', lazy='dynamic', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Job {self.title}>'
    
    def validate(self):
        """Validate job data"""
        errors = []
        
        if not self.title or len(self.title.strip()) < 3:
            errors.append("Job title must be at least 3 characters long")
        
        if not self.description or len(self.description.strip()) < 50:
            errors.append("Job description must be at least 50 characters long")
        
        if not self.location and not self.remote_allowed:
            errors.append("Location is required unless remote work is allowed")
        
        if not self.job_type:
            errors.append("Job type is required")
        
        if self.salary_range and not self._is_valid_salary_range(self.salary_range):
            errors.append("Invalid salary range format. Use format like '$50,000 - $70,000'")
        
        return errors
    
    def _is_valid_salary_range(self, salary_range):
        """Validate salary range format"""
        import re
        # Basic validation for salary range format
        pattern = r'^\$?[\d,]+(?:\s*-\s*\$?[\d,]+)?(?:\s*(?:per\s+)?(?:year|month|hour|annually|monthly|hourly))?$'
        return bool(re.match(pattern, salary_range, re.IGNORECASE))
    
    def get_skills_list(self):
        """Get skills as a list"""
        if not self.skills_required:
            return []
        return [skill.strip() for skill in self.skills_required.split(',') if skill.strip()]
    
    def set_skills_list(self, skills_list):
        """Set skills from a list"""
        self.skills_required = ', '.join(skills_list) if skills_list else None
    
    def get_hiring_stages_list(self):
        """Get hiring stages as a list"""
        if not self.hiring_stages:
            return []
        import json
        try:
            return json.loads(self.hiring_stages)
        except:
            return []
    
    def set_hiring_stages_list(self, stages_list):
        """Set hiring stages from a list"""
        import json
        self.hiring_stages = json.dumps(stages_list) if stages_list else None
    
    def is_published(self):
        """Check if job is published"""
        return self.status == 'published'
    
    def is_draft(self):
        """Check if job is draft"""
        return self.status == 'draft'
    
    def is_archived(self):
        """Check if job is archived"""
        return self.status == 'archived'
    
    def can_be_published(self):
        """Check if job can be published"""
        return self.status in ['draft', 'pending'] and len(self.validate()) == 0

class JobApplication(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey('job.id'), nullable=False)
    jobseeker_id = db.Column(db.Integer, db.ForeignKey('job_seeker_profile.id'), nullable=False)
    status = db.Column(db.String(20), default='new')  # 'new', 'reviewed', 'shortlisted', 'rejected', 'hired'
    cover_letter = db.Column(db.Text)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    interview_scheduled = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    
    interviews = db.relationship('Interview', backref='application', lazy='dynamic', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<JobApplication {self.job.title} - {self.jobseeker.full_name}>'

class Interview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('job_application.id'), nullable=False)
    jobseeker_id = db.Column(db.Integer, db.ForeignKey('job_seeker_profile.id'), nullable=False)
    enterprise_id = db.Column(db.Integer, db.ForeignKey('enterprise_profile.id'), nullable=False)
    starts_at_utc = db.Column(db.DateTime, nullable=False)
    timezone = db.Column(db.String(64), nullable=False)
    duration_minutes = db.Column(db.Integer, default=60)
    type = db.Column(db.String(20), default='virtual')  # 'virtual' | 'onsite' | 'phone'
    location = db.Column(db.String(200))
    virtual_link = db.Column(db.String(500))
    status = db.Column(db.String(20), default='proposed')  # 'proposed','accepted','declined','reschedule_requested','completed'
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    scorecards = db.relationship('Scorecard', backref='interview', lazy='dynamic', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Interview {self.jobseeker.full_name} - {self.starts_at_utc}>'

class Scorecard(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('job_application.id'), nullable=False)
    interview_id = db.Column(db.Integer, db.ForeignKey('interview.id'), nullable=True)
    jobseeker_id = db.Column(db.Integer, db.ForeignKey('job_seeker_profile.id'), nullable=False)
    enterprise_id = db.Column(db.Integer, db.ForeignKey('enterprise_profile.id'), nullable=False)
    
    # Overall ratings
    overall_rating = db.Column(db.Integer)  # 1-5 scale
    technical_skills = db.Column(db.Integer)  # 1-5 scale
    communication = db.Column(db.Integer)  # 1-5 scale
    problem_solving = db.Column(db.Integer)  # 1-5 scale
    cultural_fit = db.Column(db.Integer)  # 1-5 scale
    experience_relevance = db.Column(db.Integer)  # 1-5 scale
    
    # Detailed feedback
    strengths = db.Column(db.Text)
    weaknesses = db.Column(db.Text)
    recommendations = db.Column(db.Text)
    additional_notes = db.Column(db.Text)
    
    # Decision
    recommendation = db.Column(db.String(20))  # 'hire', 'no_hire', 'maybe', 'strong_hire'
    salary_expectation = db.Column(db.String(100))
    availability = db.Column(db.String(100))
    
    # Metadata
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Scorecard {self.jobseeker.full_name} - {self.overall_rating}/5>'
    
    def get_average_rating(self):
        """Calculate average rating from all scored categories"""
        ratings = [
            self.technical_skills,
            self.communication,
            self.problem_solving,
            self.cultural_fit,
            self.experience_relevance
        ]
        valid_ratings = [r for r in ratings if r is not None]
        return sum(valid_ratings) / len(valid_ratings) if valid_ratings else 0
    
    def get_rating_color(self, rating):
        """Get Bootstrap color class for rating"""
        if rating >= 4:
            return 'success'
        elif rating >= 3:
            return 'warning'
        else:
            return 'danger'

class Resume(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    jobseeker_id = db.Column(db.Integer, db.ForeignKey('job_seeker_profile.id'), nullable=False)
    template_name = db.Column(db.String(50), default='basic')
    summary = db.Column(db.Text)
    skills = db.Column(db.JSON)  # list of strings
    experience = db.Column(db.JSON)  # list of {company, role, start, end, description}
    education = db.Column(db.JSON)  # list of {institution, degree, start, end, details}
    pdf_path = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ApplicationNote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    application_id = db.Column(db.Integer, db.ForeignKey('job_application.id'), nullable=False)
    enterprise_id = db.Column(db.Integer, db.ForeignKey('enterprise_profile.id'), nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    note_type = db.Column(db.String(20), default='general')  # 'general', 'interview', 'reference', 'background'
    title = db.Column(db.String(200))
    content = db.Column(db.Text, nullable=False)
    is_private = db.Column(db.Boolean, default=False)  # Private notes only visible to creator
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    application = db.relationship('JobApplication', backref='notes_list')
    creator = db.relationship('User', backref='created_notes')
    
    def __repr__(self):
        return f'<ApplicationNote {self.title or "Untitled"} - {self.created_at}>'

class ResumeDocument(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    jobseeker_id = db.Column(db.Integer, db.ForeignKey('job_seeker_profile.id'), nullable=False)
    doc_type = db.Column(db.String(20), nullable=False)  # 'cv' | 'certificate'
    original_filename = db.Column(db.String(255))
    encrypted_path = db.Column(db.String(500))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

class ConsentLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    action = db.Column(db.String(50), nullable=False)  # 'linkedin_import', 'resume_parse', 'data_export', 'account_delete'
    consent_text = db.Column(db.Text, nullable=False)
    ip_address = db.Column(db.String(64))
    user_agent = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class DeletionRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='requested')  # 'requested','processed','rejected'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    processed_at = db.Column(db.DateTime)

class OTPToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    token = db.Column(db.String(10), nullable=False)
    purpose = db.Column(db.String(50), nullable=False)  # 'login', 'reset_password'
    expires_at = db.Column(db.DateTime, nullable=False)
    is_used = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref='otp_tokens')
