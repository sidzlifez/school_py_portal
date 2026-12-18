#!/usr/bin/env python3
"""
School Portal - Setup Script
============================
This script helps initialize the School Portal application.
Run this script to set up the database and create default data.
"""

import os
import sys

# Check Python version
if sys.version_info < (3, 8):
    print("Error: Python 3.8 or higher is required.")
    sys.exit(1)

def check_dependencies():
    """Check if required packages are installed"""
    try:
        import flask
        import flask_sqlalchemy
        import flask_login
        import werkzeug
        print("✓ All required packages are installed.")
        return True
    except ImportError as e:
        print(f"✗ Missing package: {e}")
        print("\nPlease install required packages:")
        print("  pip install -r requirements.txt")
        return False

def setup_database():
    """Initialize the database"""
    print("\nSetting up database...")
    
    try:
        from app import app, init_db
        
        with app.app_context():
            init_db()
        
        print("✓ Database initialized successfully.")
        return True
    except Exception as e:
        print(f"✗ Error setting up database: {e}")
        return False

def create_upload_folder():
    """Create upload folder if it doesn't exist"""
    upload_folder = 'static/uploads'
    
    if not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
        print(f"✓ Created upload folder: {upload_folder}")
    else:
        print(f"✓ Upload folder already exists: {upload_folder}")

def print_welcome():
    """Print welcome message"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║              SCHOOL PORTAL - SETUP SCRIPT                    ║
║                                                              ║
║  A complete school management system                         ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")

def print_success():
    """Print success message"""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║              SETUP COMPLETED SUCCESSFULLY!                   ║
║                                                              ║
║  You can now run the application with:                       ║
║                                                              ║
║      python app.py                                           ║
║                                                              ║
║  Then open your browser and go to:                           ║
║                                                              ║
║      http://localhost:5000                                   ║
║                                                              ║
║  Default Admin Login:                                        ║
║      Username: admin                                         ║
║      Password: admin123                                      ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")

def main():
    """Main setup function"""
    print_welcome()
    
    # Check dependencies
    print("Checking dependencies...")
    if not check_dependencies():
        sys.exit(1)
    
    # Create upload folder
    print("\nCreating upload folder...")
    create_upload_folder()
    
    # Setup database
    if not setup_database():
        sys.exit(1)
    
    print_success()

if __name__ == '__main__':
    main()
