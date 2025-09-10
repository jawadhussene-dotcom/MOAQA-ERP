# MOAQA Job Portal & ERP Platform

## Overview

MOAQA is a comprehensive job portal and ERP platform built with Flask that connects job seekers with enterprises. The platform features a three-tier user system (SuperAdmin, Enterprise, JobSeeker) with role-based access control, job posting and application management, and secure file handling with encryption. The system includes SuperAdmin job approval workflows, enterprise dashboards for managing postings and applications, and job seeker profiles with resume upload capabilities.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Web Framework Architecture
- **Flask-based MVC Pattern**: Built on Flask with blueprint-based route organization for modular development
- **Template Engine**: Jinja2 templating with base template inheritance for consistent UI
- **Static Asset Management**: Organized CSS/JS files with Bootstrap 5 and Font Awesome integration

### Database Architecture
- **SQLAlchemy ORM**: Uses Flask-SQLAlchemy with declarative base for database models
- **Multi-Profile System**: User model with one-to-one relationships to EnterpriseProfile and JobSeekerProfile
- **Job Management**: Job model linked to enterprises with application tracking capabilities
- **Configurable Database**: Supports both SQLite (development) and PostgreSQL (production) via DATABASE_URL

### Authentication & Security
- **Flask-Login Integration**: Session-based authentication with role-based access control
- **Multi-Factor Authentication**: OTP-based email verification for SuperAdmin access
- **Password Security**: Werkzeug password hashing with secure password storage
- **File Encryption**: Fernet-based symmetric encryption for uploaded resume files

### User Role System
- **SuperAdmin**: Platform management with job approval workflows and user oversight
- **Enterprise**: Company profiles with job posting, application management, and candidate tracking
- **JobSeeker**: Personal profiles with resume upload, job search, and application tracking

### File Management
- **Secure File Uploads**: Validated file types (PDF, DOC, DOCX, TXT) with size restrictions
- **Encrypted Storage**: Resume files encrypted at rest with configurable encryption keys
- **Temporary Decryption**: On-demand file decryption for authorized access

### Email System
- **Flask-Mail Integration**: SMTP-based email service for OTP delivery and notifications
- **Configurable SMTP**: Environment-based email server configuration
- **Multi-Purpose Messaging**: OTP verification, application notifications, and system alerts

### UI/UX Architecture
- **Responsive Design**: Bootstrap 5-based responsive layout with mobile-first approach
- **Gradient Theme**: White background with blue gradient components and consistent branding
- **Component-Based Templates**: Reusable template components with consistent styling patterns
- **Interactive Features**: JavaScript-enhanced forms with validation and user feedback

## External Dependencies

### Core Framework Dependencies
- **Flask**: Web application framework with SQLAlchemy, Login, and Mail extensions
- **SQLAlchemy**: ORM for database operations with migration support
- **Werkzeug**: WSGI utilities for password hashing and file handling

### Frontend Dependencies
- **Bootstrap 5**: CSS framework for responsive design and UI components
- **Font Awesome 6**: Icon library for consistent iconography
- **JavaScript**: Vanilla JS for form validation and interactive features

### Security & Encryption
- **Cryptography (Fernet)**: Symmetric encryption for file security
- **Flask-Login**: User session management and authentication

### Email Services
- **Flask-Mail**: Email sending capabilities with SMTP support
- **SMTP Servers**: Configurable email providers (Gmail, custom SMTP)

### Production Infrastructure
- **ProxyFix Middleware**: Support for reverse proxy deployments
- **Environment Configuration**: Environment variable-based configuration for deployment flexibility
- **Database Connection Pooling**: SQLAlchemy connection pooling with health checks