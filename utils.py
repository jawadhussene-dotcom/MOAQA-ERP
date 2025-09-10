import os
import hashlib
from cryptography.fernet import Fernet
from flask import current_app

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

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
