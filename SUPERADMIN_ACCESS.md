# SuperAdmin Anonymous Access

## Overview
This feature provides secure anonymous access to the SuperAdmin dashboard using a secret key, eliminating the need for traditional username/password authentication.

## Usage

### Anonymous Access URL
```
http://127.0.0.1:5000/admin-access/moaqa-superadmin-2024
```

### How It Works
1. The system checks the provided secret key against the environment variable `SUPERADMIN_SECRET_KEY`
2. If the key matches, it automatically logs in the first active SuperAdmin user
3. The user is redirected to the SuperAdmin dashboard

### Security Features
- **Secret Key Protection**: The secret key is stored in an environment variable
- **Default Key**: `moaqa-superadmin-2024` (can be changed via environment variable)
- **Single SuperAdmin**: Only the first active SuperAdmin account is used
- **Automatic Login**: No password required, but key must be exact match

### Environment Configuration
Set the `SUPERADMIN_SECRET_KEY` environment variable to customize the secret key:

```bash
# Windows
set SUPERADMIN_SECRET_KEY=your-custom-secret-key

# Linux/Mac
export SUPERADMIN_SECRET_KEY=your-custom-secret-key
```

### Default SuperAdmin Account
- **Email**: admin@moaqa.com
- **Password**: admin123
- **Username**: superadmin

### Access Levels
- **Anonymous Access**: `/admin-access/<secret_key>` - Direct dashboard access
- **Regular Login**: `/superadmin/login` - Traditional username/password login
- **Dashboard**: `/superadmin/dashboard` - Main SuperAdmin interface

## Security Recommendations
1. **Change Default Key**: Set a custom `SUPERADMIN_SECRET_KEY` in production
2. **Use HTTPS**: Always use HTTPS in production environments
3. **Monitor Access**: Log all SuperAdmin access attempts
4. **Regular Rotation**: Periodically change the secret key
5. **Restrict IP**: Consider IP whitelisting for additional security

## Example URLs
- **Development**: `http://127.0.0.1:5000/admin-access/moaqa-superadmin-2024`
- **Production**: `https://yourdomain.com/admin-access/your-custom-secret-key`

## Troubleshooting
- **Invalid Key Error**: Check that the secret key matches exactly
- **SuperAdmin Not Found**: Ensure at least one active SuperAdmin account exists
- **Access Denied**: Verify the SuperAdmin account is active (`active=True`)

## Implementation Details
- **Route**: `@main_bp.route('/admin-access/<secret_key>')`
- **Method**: GET
- **Authentication**: None (anonymous)
- **Redirect**: SuperAdmin dashboard on success
- **Error Handling**: Redirects to home page with error message on failure
