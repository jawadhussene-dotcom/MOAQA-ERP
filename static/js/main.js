// Main JavaScript file for MOAQA website

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    var tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    var tooltipList = tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Auto-hide alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.transition = 'opacity 0.5s ease';
            alert.style.opacity = '0';
            setTimeout(() => {
                alert.remove();
            }, 500);
        }, 5000);
    });

    // Job search functionality
    const jobSearchForm = document.getElementById('jobSearchForm');
    if (jobSearchForm) {
        jobSearchForm.addEventListener('submit', function(e) {
            const keyword = document.getElementById('keyword').value.trim();
            const location = document.getElementById('location').value.trim();
            
            if (!keyword && !location) {
                e.preventDefault();
                showAlert('Please enter a keyword or location to search.', 'warning');
            }
        });
    }

    // Form validation
    const forms = document.querySelectorAll('.needs-validation');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            if (!form.checkValidity()) {
                e.preventDefault();
                e.stopPropagation();
            }
            form.classList.add('was-validated');
        });
    });

    // Password strength indicator
    const passwordInput = document.getElementById('password');
    if (passwordInput) {
        passwordInput.addEventListener('input', function() {
            const strength = checkPasswordStrength(this.value);
            updatePasswordStrengthIndicator(strength);
        });
    }

    // File upload preview
    const resumeInput = document.getElementById('resume');
    if (resumeInput) {
        resumeInput.addEventListener('change', function() {
            const file = this.files[0];
            const preview = document.getElementById('resumePreview');
            
            if (file) {
                const fileSize = (file.size / 1024 / 1024).toFixed(2); // MB
                const fileName = file.name;
                
                if (fileSize > 16) {
                    showAlert('File size must be less than 16MB.', 'error');
                    this.value = '';
                    return;
                }
                
                if (preview) {
                    preview.innerHTML = `
                        <div class="alert alert-info">
                            <i class="fas fa-file-pdf"></i>
                            Selected: ${fileName} (${fileSize} MB)
                        </div>
                    `;
                }
            }
        });
    }

    // Job application modal
    const applyButtons = document.querySelectorAll('.apply-btn');
    applyButtons.forEach(button => {
        button.addEventListener('click', function() {
            const jobId = this.dataset.jobId;
            const jobTitle = this.dataset.jobTitle;
            
            document.getElementById('applyJobId').value = jobId;
            document.getElementById('applyJobTitle').textContent = jobTitle;
        });
    });

    // Status update confirmation
    const statusForms = document.querySelectorAll('.status-update-form');
    statusForms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const newStatus = form.querySelector('select[name="status"]').value;
            const applicantName = form.dataset.applicantName;
            
            if (!confirm(`Are you sure you want to change the status to "${newStatus}" for ${applicantName}?`)) {
                e.preventDefault();
            }
        });
    });

    // Smooth scrolling for anchor links
    const anchorLinks = document.querySelectorAll('a[href^="#"]');
    anchorLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth',
                    block: 'start'
                });
            }
        });
    });

    // Search filters toggle
    const filterToggle = document.getElementById('filterToggle');
    const filterCollapse = document.getElementById('filterCollapse');
    if (filterToggle && filterCollapse) {
        filterToggle.addEventListener('click', function() {
            filterCollapse.classList.toggle('show');
            this.querySelector('i').classList.toggle('fa-chevron-down');
            this.querySelector('i').classList.toggle('fa-chevron-up');
        });
    }

    // Auto-refresh for dashboard notifications
    if (window.location.pathname.includes('dashboard')) {
        setInterval(checkForUpdates, 300000); // Check every 5 minutes
    }
});

// Utility functions
function showAlert(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    const container = document.querySelector('.container');
    if (container) {
        container.insertBefore(alertDiv, container.firstChild);
        
        // Auto-hide after 5 seconds
        setTimeout(() => {
            alertDiv.style.opacity = '0';
            setTimeout(() => alertDiv.remove(), 500);
        }, 5000);
    }
}

function checkPasswordStrength(password) {
    let strength = 0;
    const checks = {
        length: password.length >= 8,
        lowercase: /[a-z]/.test(password),
        uppercase: /[A-Z]/.test(password),
        numbers: /\d/.test(password),
        special: /[!@#$%^&*(),.?":{}|<>]/.test(password)
    };
    
    Object.values(checks).forEach(check => {
        if (check) strength++;
    });
    
    return {
        score: strength,
        checks: checks
    };
}

function updatePasswordStrengthIndicator(strength) {
    const indicator = document.getElementById('passwordStrength');
    if (!indicator) return;
    
    const levels = ['Very Weak', 'Weak', 'Fair', 'Good', 'Strong'];
    const colors = ['#dc3545', '#fd7e14', '#ffc107', '#20c997', '#28a745'];
    
    const level = Math.min(strength.score, 4);
    indicator.innerHTML = `
        <div class="progress mb-2" style="height: 6px;">
            <div class="progress-bar" role="progressbar" 
                 style="width: ${(level + 1) * 20}%; background-color: ${colors[level]};">
            </div>
        </div>
        <small class="text-muted">Password strength: <span style="color: ${colors[level]};">${levels[level]}</span></small>
    `;
}

function checkForUpdates() {
    // This would normally make an AJAX call to check for new notifications
    // For now, we'll just log that the check happened
    console.log('Checking for updates...');
}

// Job search with filters
function filterJobs() {
    const form = document.getElementById('jobSearchForm');
    if (form) {
        form.submit();
    }
}

// Clear all filters
function clearFilters() {
    const form = document.getElementById('jobSearchForm');
    if (form) {
        form.querySelectorAll('input, select').forEach(input => {
            input.value = '';
        });
        form.submit();
    }
}

// Format currency for salary display
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD'
    }).format(amount);
}

// Format date for display
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
    });
}

// Copy text to clipboard
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(function() {
        showAlert('Copied to clipboard!', 'success');
    }, function() {
        showAlert('Failed to copy to clipboard.', 'error');
    });
}

// Confirm action with custom message
function confirmAction(message, callback) {
    if (confirm(message)) {
        callback();
    }
}

// Loading spinner utility
function showLoading(element) {
    const spinner = document.createElement('div');
    spinner.className = 'spinner-border spinner-border-sm me-2';
    spinner.setAttribute('role', 'status');
    element.prepend(spinner);
    element.disabled = true;
}

function hideLoading(element) {
    const spinner = element.querySelector('.spinner-border');
    if (spinner) {
        spinner.remove();
    }
    element.disabled = false;
}

// Jobseeker sidebar active highlighting and smooth scroll
(function() {
    document.addEventListener('DOMContentLoaded', function() {
        const sidebar = document.getElementById('jsSidebar');
        if (!sidebar) return;

        const links = Array.from(sidebar.querySelectorAll('.js-nav-link'));
        const sections = links
            .map(a => a.getAttribute('data-nav-target'))
            .filter(Boolean)
            .map(sel => document.querySelector(sel))
            .filter(Boolean);

        function setActiveByHash() {
            const hash = window.location.hash;
            links.forEach(a => a.classList.remove('active'));
            const active = links.find(a => a.getAttribute('href').endsWith(hash) || a.getAttribute('data-nav-target') === hash);
            if (active) active.classList.add('active');
        }

        function setActiveByScroll() {
            let current = null;
            sections.forEach(sec => {
                const rect = sec.getBoundingClientRect();
                if (rect.top <= 100 && rect.bottom >= 100) current = '#' + sec.id;
            });
            if (current) {
                links.forEach(a => a.classList.remove('active'));
                const active = links.find(a => a.getAttribute('data-nav-target') === current);
                if (active) active.classList.add('active');
            }
        }

        // Smooth scroll for sidebar anchors
        links.forEach(a => {
            const targetSel = a.getAttribute('data-nav-target');
            if (!targetSel) return;
            a.addEventListener('click', function(e) {
                const target = document.querySelector(targetSel);
                if (!target) return;
                e.preventDefault();
                target.scrollIntoView({ behavior: 'smooth', block: 'start' });
                history.replaceState(null, '', targetSel);
                setActiveByHash();
            });
        });

        window.addEventListener('hashchange', setActiveByHash);
        window.addEventListener('scroll', setActiveByScroll, { passive: true });
        setActiveByHash();
    });
})();
