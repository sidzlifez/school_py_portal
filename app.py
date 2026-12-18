"""
School Portal - Main Application File
======================================
A complete school management system with Admin, Teacher, and Student dashboards.

Features:
- Multi-role authentication (Admin, Teacher, Student)
- Student and Teacher management
- Class, Section, Subject, and Timetable management
- Attendance tracking
- Results/Marks management
- Notice/Announcement system
- Profile management
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, date
from functools import wraps
from dotenv import load_dotenv
import os
import json

# Load environment variables from .env file
load_dotenv()

# Initialize Flask Application
app = Flask(__name__)

# Configuration (reads from .env in production)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-this-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.environ.get('UPLOAD_FOLDER', 'static/uploads')
app.config['MAX_CONTENT_LENGTH'] = int(os.environ.get('MAX_CONTENT_LENGTH', 16 * 1024 * 1024))  # 16MB max

# Initialize Extensions
db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please login to access this page.'
login_manager.login_message_category = 'info'

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


# ============================================
# DATABASE MODELS
# ============================================

class User(UserMixin, db.Model):
    """Base User model for authentication"""
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin', 'teacher', 'student'
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __mapper_args__ = {
        'polymorphic_identity': 'user',
        'polymorphic_on': role
    }

    def set_password(self, password):
        """Hash and set user password"""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify user password"""
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        """Return user ID for Flask-Login"""
        return str(self.id)


class Admin(User):
    """Admin user model"""
    __tablename__ = 'admins'
    id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20))

    __mapper_args__ = {
        'polymorphic_identity': 'admin',
    }


class Teacher(User):
    """Teacher user model"""
    __tablename__ = 'teachers'
    id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    qualification = db.Column(db.String(200))
    address = db.Column(db.Text)
    joining_date = db.Column(db.Date, default=date.today)

    __mapper_args__ = {
        'polymorphic_identity': 'teacher',
    }


class Student(User):
    """Student user model"""
    __tablename__ = 'students'
    id = db.Column(db.Integer, db.ForeignKey('users.id'), primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    roll_number = db.Column(db.String(20), unique=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('classes.id'))
    section_id = db.Column(db.Integer, db.ForeignKey('sections.id'))
    phone = db.Column(db.String(20))
    address = db.Column(db.Text)
    date_of_birth = db.Column(db.Date)
    guardian_name = db.Column(db.String(100))
    guardian_phone = db.Column(db.String(20))
    admission_date = db.Column(db.Date, default=date.today)

    class_info = db.relationship('Class', backref='students')
    section_info = db.relationship('Section', backref='students')

    __mapper_args__ = {
        'polymorphic_identity': 'student',
    }


class Class(db.Model):
    """Class model (e.g., Grade 1, Grade 2)"""
    __tablename__ = 'classes'
    id = db.Column(db.Integer, primary_key=True)
    class_name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Section(db.Model):
    """Section model (e.g., A, B, C)"""
    __tablename__ = 'sections'
    id = db.Column(db.Integer, primary_key=True)
    section_name = db.Column(db.String(10), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('classes.id'))

    class_info = db.relationship('Class', backref='sections')


class Subject(db.Model):
    """Subject model"""
    __tablename__ = 'subjects'
    id = db.Column(db.Integer, primary_key=True)
    subject_name = db.Column(db.String(100), nullable=False)
    subject_code = db.Column(db.String(20), unique=True)
    description = db.Column(db.Text)


class Attendance(db.Model):
    """Attendance tracking model"""
    __tablename__ = 'attendance'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # 'present', 'absent', 'late'
    marked_by = db.Column(db.Integer, db.ForeignKey('teachers.id'))
    remarks = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship('Student', backref='attendance_records')
    teacher = db.relationship('Teacher', backref='marked_attendance')


class Result(db.Model):
    """Student results/marks model"""
    __tablename__ = 'results'
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('students.id'), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False)
    exam_name = db.Column(db.String(100), nullable=False)
    marks_obtained = db.Column(db.Float, nullable=False)
    total_marks = db.Column(db.Float, default=100)
    grade = db.Column(db.String(5))
    remarks = db.Column(db.String(255))
    uploaded_by = db.Column(db.Integer, db.ForeignKey('teachers.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    student = db.relationship('Student', backref='results')
    subject = db.relationship('Subject', backref='results')
    teacher = db.relationship('Teacher', backref='uploaded_results')


class Notice(db.Model):
    """Notice/Announcement model"""
    __tablename__ = 'notices'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    message = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50))  # 'general', 'exam', 'event', 'urgent'
    posted_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    target_audience = db.Column(db.String(50), default='all')  # 'all', 'students', 'teachers'
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expiry_date = db.Column(db.Date)

    author = db.relationship('User', backref='notices')


class Timetable(db.Model):
    """Timetable/Schedule model"""
    __tablename__ = 'timetable'
    id = db.Column(db.Integer, primary_key=True)
    class_id = db.Column(db.Integer, db.ForeignKey('classes.id'))
    section_id = db.Column(db.Integer, db.ForeignKey('sections.id'))
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'))
    teacher_id = db.Column(db.Integer, db.ForeignKey('teachers.id'))
    day_of_week = db.Column(db.String(20), nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    room_number = db.Column(db.String(20))

    class_info = db.relationship('Class', backref='timetable_entries')
    section_info = db.relationship('Section', backref='timetable_entries')
    subject = db.relationship('Subject', backref='timetable_entries')
    teacher = db.relationship('Teacher', backref='timetable_entries')


class SchoolInfo(db.Model):
    """School information/settings model"""
    __tablename__ = 'school_info'
    id = db.Column(db.Integer, primary_key=True)
    school_name = db.Column(db.String(200), nullable=False)
    address = db.Column(db.Text)
    phone = db.Column(db.String(50))
    email = db.Column(db.String(100))
    website = db.Column(db.String(100))
    principal_name = db.Column(db.String(100))
    established_year = db.Column(db.Integer)
    logo_path = db.Column(db.String(255))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ============================================
# USER LOADER & UTILITIES
# ============================================

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def calculate_grade(marks, total):
    percentage = (marks / total) * 100
    if percentage >= 90:
        return 'A+'
    elif percentage >= 80:
        return 'A'
    elif percentage >= 70:
        return 'B+'
    elif percentage >= 60:
        return 'B'
    elif percentage >= 50:
        return 'C'
    elif percentage >= 40:
        return 'D'
    else:
        return 'F'


def get_attendance_percentage(student_id):
    total_days = Attendance.query.filter_by(student_id=student_id).count()
    if total_days == 0:
        return 100
    present_days = Attendance.query.filter_by(student_id=student_id, status='present').count()
    return round((present_days / total_days) * 100, 2)


def require_role(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash('Please login to access this page.', 'warning')
                return redirect(url_for('login'))
            if current_user.role not in roles:
                flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


# ============================================
# ROUTES - AUTHENTICATION
# ============================================

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        role = request.form.get('role', '')

        if not username or not password:
            flash('Please enter both username and password.', 'warning')
            return render_template('login.html')

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            if role and user.role != role:
                flash(f'Invalid role selected. This user is a {user.role}.', 'danger')
                return render_template('login.html')

            if not user.is_active:
                flash('Your account has been deactivated. Please contact admin.', 'danger')
                return render_template('login.html')

            login_user(user, remember=True)
            flash(f'Welcome back, {username}!', 'success')

            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'danger')

    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin':
        return redirect(url_for('admin_dashboard'))
    elif current_user.role == 'teacher':
        return redirect(url_for('teacher_dashboard'))
    elif current_user.role == 'student':
        return redirect(url_for('student_dashboard'))
    else:
        flash('Unknown user role.', 'danger')
        return redirect(url_for('logout'))


# ============================================
# ROUTES - ADMIN DASHBOARD
# ============================================

@app.route('/admin/dashboard')
@login_required
@require_role('admin')
def admin_dashboard():
    total_students = Student.query.count()
    total_teachers = Teacher.query.count()
    total_classes = Class.query.count()
    total_notices = Notice.query.filter_by(is_active=True).count()
    recent_notices = Notice.query.order_by(Notice.created_at.desc()).limit(5).all()
    recent_students = Student.query.order_by(Student.created_at.desc()).limit(5).all()

    return render_template('admin_dashboard.html',
                           total_students=total_students,
                           total_teachers=total_teachers,
                           total_classes=total_classes,
                           total_notices=total_notices,
                           recent_notices=recent_notices,
                           recent_students=recent_students)


@app.route('/admin/students')
@login_required
@require_role('admin')
def admin_students():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    class_filter = request.args.get('class', '')

    query = Student.query
    if search:
        query = query.filter(
            db.or_(
                Student.full_name.contains(search),
                Student.roll_number.contains(search),
                Student.email.contains(search)
            )
        )
    if class_filter:
        query = query.filter_by(class_id=class_filter)

    students = query.order_by(Student.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    classes = Class.query.all()

    return render_template('admin_students.html',
                           students=students,
                           classes=classes,
                           search=search,
                           class_filter=class_filter)


@app.route('/admin/student/add', methods=['GET', 'POST'])
@login_required
@require_role('admin')
def add_student():
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        roll_number = request.form.get('roll_number', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        class_id = request.form.get('class_id')
        section_id = request.form.get('section_id')
        phone = request.form.get('phone', '')
        address = request.form.get('address', '')
        date_of_birth = request.form.get('date_of_birth')
        guardian_name = request.form.get('guardian_name', '')
        guardian_phone = request.form.get('guardian_phone', '')

        if not all([full_name, roll_number, email, username, password]):
            flash('Please fill in all required fields.', 'warning')
            return render_template('add_student.html', classes=Class.query.all())

        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return render_template('add_student.html', classes=Class.query.all())

        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'danger')
            return render_template('add_student.html', classes=Class.query.all())

        if Student.query.filter_by(roll_number=roll_number).first():
            flash('Roll number already exists.', 'danger')
            return render_template('add_student.html', classes=Class.query.all())

        new_student = Student(
            username=username,
            email=email,
            full_name=full_name,
            roll_number=roll_number,
            class_id=class_id if class_id else None,
            section_id=section_id if section_id else None,
            phone=phone,
            address=address,
            guardian_name=guardian_name,
            guardian_phone=guardian_phone
        )

        if date_of_birth:
            new_student.date_of_birth = datetime.strptime(date_of_birth, '%Y-%m-%d').date()

        new_student.set_password(password)
        db.session.add(new_student)
        db.session.commit()

        flash(f'Student {full_name} added successfully!', 'success')
        return redirect(url_for('admin_students'))

    return render_template('add_student.html', classes=Class.query.all())


@app.route('/admin/student/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@require_role('admin')
def edit_student(id):
    student = Student.query.get_or_404(id)

    if request.method == 'POST':
        student.full_name = request.form.get('full_name', '').strip()
        student.roll_number = request.form.get('roll_number', '').strip()
        student.email = request.form.get('email', '').strip()
        student.username = request.form.get('username', '').strip()
        student.class_id = request.form.get('class_id') or None
        student.section_id = request.form.get('section_id') or None
        student.phone = request.form.get('phone', '')
        student.address = request.form.get('address', '')
        student.guardian_name = request.form.get('guardian_name', '')
        student.guardian_phone = request.form.get('guardian_phone', '')

        date_of_birth = request.form.get('date_of_birth')
        if date_of_birth:
            student.date_of_birth = datetime.strptime(date_of_birth, '%Y-%m-%d').date()

        new_password = request.form.get('password', '')
        if new_password:
            student.set_password(new_password)

        db.session.commit()
        flash('Student updated successfully!', 'success')
        return redirect(url_for('admin_students'))

    classes = Class.query.all()
    sections = Section.query.filter_by(class_id=student.class_id).all()
    return render_template('edit_student.html', student=student, classes=classes, sections=sections)


@app.route('/admin/student/delete/<int:id>', methods=['POST'])
@login_required
@require_role('admin')
def delete_student(id):
    student = Student.query.get_or_404(id)
    Attendance.query.filter_by(student_id=id).delete()
    Result.query.filter_by(student_id=id).delete()
    db.session.delete(student)
    db.session.commit()
    flash('Student deleted successfully!', 'success')
    return redirect(url_for('admin_students'))


@app.route('/admin/teachers')
@login_required
@require_role('admin')
def admin_teachers():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')

    query = Teacher.query
    if search:
        query = query.filter(
            db.or_(
                Teacher.full_name.contains(search),
                Teacher.subject.contains(search),
                Teacher.email.contains(search)
            )
        )

    teachers = query.order_by(Teacher.created_at.desc()).paginate(
        page=page, per_page=20, error_out=False
    )
    return render_template('admin_teachers.html', teachers=teachers, search=search)


@app.route('/admin/teacher/add', methods=['GET', 'POST'])
@login_required
@require_role('admin')
def add_teacher():
    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip()
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        subject = request.form.get('subject', '')
        phone = request.form.get('phone', '')
        qualification = request.form.get('qualification', '')
        address = request.form.get('address', '')

        if not all([full_name, email, username, password]):
            flash('Please fill in all required fields.', 'warning')
            return render_template('add_teacher.html')

        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return render_template('add_teacher.html')

        if User.query.filter_by(email=email).first():
            flash('Email already exists.', 'danger')
            return render_template('add_teacher.html')

        new_teacher = Teacher(
            username=username,
            email=email,
            full_name=full_name,
            subject=subject,
            phone=phone,
            qualification=qualification,
            address=address
        )
        new_teacher.set_password(password)
        db.session.add(new_teacher)
        db.session.commit()

        flash(f'Teacher {full_name} added successfully!', 'success')
        return redirect(url_for('admin_teachers'))

    return render_template('add_teacher.html')


@app.route('/admin/teacher/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@require_role('admin')
def edit_teacher(id):
    teacher = Teacher.query.get_or_404(id)

    if request.method == 'POST':
        teacher.full_name = request.form.get('full_name', '').strip()
        teacher.email = request.form.get('email', '').strip()
        teacher.username = request.form.get('username', '').strip()
        teacher.subject = request.form.get('subject', '')
        teacher.phone = request.form.get('phone', '')
        teacher.qualification = request.form.get('qualification', '')
        teacher.address = request.form.get('address', '')

        new_password = request.form.get('password', '')
        if new_password:
            teacher.set_password(new_password)

        db.session.commit()
        flash('Teacher updated successfully!', 'success')
        return redirect(url_for('admin_teachers'))

    return render_template('edit_teacher.html', teacher=teacher)


@app.route('/admin/teacher/delete/<int:id>', methods=['POST'])
@login_required
@require_role('admin')
def delete_teacher(id):
    teacher = Teacher.query.get_or_404(id)
    db.session.delete(teacher)
    db.session.commit()
    flash('Teacher deleted successfully!', 'success')
    return redirect(url_for('admin_teachers'))


@app.route('/admin/classes')
@login_required
@require_role('admin')
def admin_classes():
    classes = Class.query.order_by(Class.class_name).all()
    return render_template('admin_classes.html', classes=classes)


@app.route('/admin/class/add', methods=['POST'])
@login_required
@require_role('admin')
def add_class():
    class_name = request.form.get('class_name', '').strip()
    description = request.form.get('description', '')

    if not class_name:
        flash('Class name is required.', 'warning')
        return redirect(url_for('admin_classes'))

    db.session.add(Class(class_name=class_name, description=description))
    db.session.commit()
    flash('Class added successfully!', 'success')
    return redirect(url_for('admin_classes'))


@app.route('/admin/class/delete/<int:id>', methods=['POST'])
@login_required
@require_role('admin')
def delete_class(id):
    class_obj = Class.query.get_or_404(id)
    db.session.delete(class_obj)
    db.session.commit()
    flash('Class deleted successfully!', 'success')
    return redirect(url_for('admin_classes'))


# --- ADMIN: SECTIONS ---
@app.route('/admin/sections')
@login_required
@require_role('admin')
def admin_sections():
    classes = Class.query.order_by(Class.class_name).all()
    sections = Section.query.all()
    return render_template('admin_sections.html', classes=classes, sections=sections)


@app.route('/admin/section/add', methods=['POST'])
@login_required
@require_role('admin')
def add_section():
    section_name = request.form.get('section_name', '').strip()
    class_id = request.form.get('class_id')
    if section_name and class_id:
        db.session.add(Section(section_name=section_name, class_id=int(class_id)))
        db.session.commit()
        flash('Section added successfully!', 'success')
    else:
        flash('Class and Section name are required.', 'warning')
    return redirect(url_for('admin_sections'))


@app.route('/admin/section/delete/<int:id>', methods=['POST'])
@login_required
@require_role('admin')
def delete_section(id):
    section = Section.query.get_or_404(id)
    db.session.delete(section)
    db.session.commit()
    flash('Section deleted.', 'success')
    return redirect(url_for('admin_sections'))


# --- ADMIN: SUBJECTS ---
@app.route('/admin/subjects')
@login_required
@require_role('admin')
def admin_subjects():
    subjects = Subject.query.order_by(Subject.subject_name).all()
    return render_template('admin_subjects.html', subjects=subjects)


@app.route('/admin/subject/add', methods=['POST'])
@login_required
@require_role('admin')
def add_subject():
    name = request.form.get('subject_name', '').strip()
    code = request.form.get('subject_code', '').strip().upper()
    if not name or not code:
        flash('Subject name and code are required.', 'warning')
    elif Subject.query.filter_by(subject_code=code).first():
        flash('Subject code already exists.', 'danger')
    else:
        db.session.add(Subject(subject_name=name, subject_code=code))
        db.session.commit()
        flash('Subject added successfully!', 'success')
    return redirect(url_for('admin_subjects'))


@app.route('/admin/subject/delete/<int:id>', methods=['POST'])
@login_required
@require_role('admin')
def delete_subject(id):
    subject = Subject.query.get_or_404(id)
    db.session.delete(subject)
    db.session.commit()
    flash('Subject deleted.', 'success')
    return redirect(url_for('admin_subjects'))


# --- ADMIN: TIMETABLE ---
@app.route('/admin/timetable')
@login_required
@require_role('admin')
def admin_timetable():
    entries = Timetable.query.order_by(Timetable.day_of_week, Timetable.start_time).all()
    classes = Class.query.order_by(Class.class_name).all()
    sections = Section.query.all()
    subjects = Subject.query.order_by(Subject.subject_name).all()
    teachers = Teacher.query.order_by(Teacher.full_name).all()
    return render_template('admin_timetable.html', entries=entries, classes=classes,
                           sections=sections, subjects=subjects, teachers=teachers)


@app.route('/admin/timetable/add', methods=['POST'])
@login_required
@require_role('admin')
def add_timetable():
    try:
        entry = Timetable(
            class_id=int(request.form['class_id']),
            section_id=int(request.form['section_id']),
            subject_id=int(request.form['subject_id']),
            teacher_id=int(request.form['teacher_id']),
            day_of_week=request.form['day_of_week'],
            start_time=datetime.strptime(request.form['start_time'], '%H:%M').time(),
            end_time=datetime.strptime(request.form['end_time'], '%H:%M').time(),
            room_number=request.form.get('room_number', '').strip()
        )
        db.session.add(entry)
        db.session.commit()
        flash('Timetable entry added!', 'success')
    except Exception as e:
        flash(f'Could not add entry: {e}', 'danger')
    return redirect(url_for('admin_timetable'))


@app.route('/admin/timetable/delete/<int:id>', methods=['POST'])
@login_required
@require_role('admin')
def delete_timetable(id):
    entry = Timetable.query.get_or_404(id)
    db.session.delete(entry)
    db.session.commit()
    flash('Timetable entry deleted.', 'success')
    return redirect(url_for('admin_timetable'))


@app.route('/admin/notices')
@login_required
@require_role('admin')
def admin_notices():
    notices = Notice.query.order_by(Notice.created_at.desc()).all()
    return render_template('admin_notices.html', notices=notices)


@app.route('/admin/notice/add', methods=['GET', 'POST'])
@login_required
@require_role('admin')
def add_notice():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        message = request.form.get('message', '').strip()
        category = request.form.get('category', 'general')
        target_audience = request.form.get('target_audience', 'all')
        expiry_date = request.form.get('expiry_date')

        if not title or not message:
            flash('Title and message are required.', 'warning')
            return render_template('add_notice.html')

        new_notice = Notice(
            title=title,
            message=message,
            category=category,
            posted_by=current_user.id,
            target_audience=target_audience
        )
        if expiry_date:
            new_notice.expiry_date = datetime.strptime(expiry_date, '%Y-%m-%d').date()

        db.session.add(new_notice)
        db.session.commit()
        flash('Notice posted successfully!', 'success')
        return redirect(url_for('admin_notices'))

    return render_template('add_notice.html')


@app.route('/admin/notice/delete/<int:id>', methods=['POST'])
@login_required
@require_role('admin')
def delete_notice(id):
    notice = Notice.query.get_or_404(id)
    db.session.delete(notice)
    db.session.commit()
    flash('Notice deleted successfully!', 'success')
    return redirect(url_for('admin_notices'))


@app.route('/admin/school-settings', methods=['GET', 'POST'])
@login_required
@require_role('admin')
def school_settings():
    school = SchoolInfo.query.first()

    if request.method == 'POST':
        if not school:
            school = SchoolInfo()

        school.school_name = request.form.get('school_name', '').strip()
        school.address = request.form.get('address', '')
        school.phone = request.form.get('phone', '')
        school.email = request.form.get('email', '')
        school.website = request.form.get('website', '')
        school.principal_name = request.form.get('principal_name', '')

        established_year = request.form.get('established_year')
        if established_year:
            school.established_year = int(established_year)

        db.session.add(school)
        db.session.commit()
        flash('School settings updated successfully!', 'success')
        return redirect(url_for('school_settings'))

    return render_template('school_settings.html', school=school)


# ============================================
# ROUTES - TEACHER DASHBOARD
# ============================================

@app.route('/teacher/dashboard')
@login_required
@require_role('teacher')
def teacher_dashboard():
    teacher = Teacher.query.get(current_user.id)
    assigned_classes = db.session.query(Class).join(Timetable).filter(
        Timetable.teacher_id == current_user.id
    ).distinct().all()
    notices = Notice.query.filter(
        db.or_(
            Notice.target_audience == 'all',
            Notice.target_audience == 'teachers'
        ),
        Notice.is_active == True
    ).order_by(Notice.created_at.desc()).limit(5).all()

    return render_template('teacher_dashboard.html',
                           teacher=teacher,
                           assigned_classes=assigned_classes,
                           notices=notices)


@app.route('/teacher/classes')
@login_required
@require_role('teacher')
def teacher_classes():
    assigned_entries = db.session.query(Timetable, Class, Section, Subject).join(
        Class, Timetable.class_id == Class.id
    ).join(
        Section, Timetable.section_id == Section.id
    ).join(
        Subject, Timetable.subject_id == Subject.id
    ).filter(
        Timetable.teacher_id == current_user.id
    ).all()
    return render_template('teacher_classes.html', entries=assigned_entries)


@app.route('/teacher/students')
@login_required
@require_role('teacher')
def teacher_students():
    class_ids = db.session.query(Timetable.class_id).filter(
        Timetable.teacher_id == current_user.id
    ).distinct().all()
    class_ids = [c[0] for c in class_ids]

    students = Student.query.filter(
        Student.class_id.in_(class_ids) if class_ids else False
    ).order_by(Student.full_name).all()
    return render_template('teacher_students.html', students=students)


@app.route('/teacher/attendance', methods=['GET', 'POST'])
@login_required
@require_role('teacher')
def teacher_attendance():
    classes = Class.query.all()
    sections = Section.query.all()

    if request.method == 'POST':
        class_id = request.form.get('class_id')
        section_id = request.form.get('section_id')
        attendance_date = request.form.get('date')

        if class_id and attendance_date:
            students = Student.query.filter_by(
                class_id=class_id,
                section_id=section_id
            ).order_by(Student.roll_number).all()

            selected_date = datetime.strptime(attendance_date, '%Y-%m-%d').date()
            existing_attendance = {
                att.student_id: att.status
                for att in Attendance.query.filter_by(date=selected_date).all()
            }

            return render_template('mark_attendance.html',
                                   students=students,
                                   class_id=class_id,
                                   section_id=section_id,
                                   attendance_date=attendance_date,
                                   existing_attendance=existing_attendance,
                                   classes=classes,
                                   sections=sections)

    return render_template('teacher_attendance.html', classes=classes, sections=sections)


@app.route('/teacher/attendance/save', methods=['POST'])
@login_required
@require_role('teacher')
def save_attendance():
    class_id = request.form.get('class_id')
    section_id = request.form.get('section_id')
    attendance_date = request.form.get('attendance_date')
    selected_date = datetime.strptime(attendance_date, '%Y-%m-%d').date()

    students = Student.query.filter_by(class_id=class_id, section_id=section_id).all()
    for student in students:
        status = request.form.get(f'status_{student.id}', 'absent')
        existing = Attendance.query.filter_by(student_id=student.id, date=selected_date).first()
        if existing:
            existing.status = status
            existing.marked_by = current_user.id
        else:
            db.session.add(Attendance(
                student_id=student.id,
                date=selected_date,
                status=status,
                marked_by=current_user.id
            ))

    db.session.commit()
    flash('Attendance saved successfully!', 'success')
    return redirect(url_for('teacher_attendance'))


@app.route('/teacher/marks', methods=['GET', 'POST'])
@login_required
@require_role('teacher')
def teacher_marks():
    classes = Class.query.all()
    subjects = Subject.query.all()

    if request.method == 'POST':
        class_id = request.form.get('class_id')
        section_id = request.form.get('section_id')
        subject_id = request.form.get('subject_id')
        exam_name = request.form.get('exam_name')

        if class_id and subject_id and exam_name:
            students = Student.query.filter_by(
                class_id=class_id,
                section_id=section_id
            ).order_by(Student.roll_number).all()

            subject = Subject.query.get(subject_id)
            existing_marks = {
                r.student_id: r
                for r in Result.query.filter_by(subject_id=subject_id, exam_name=exam_name).all()
            }

            return render_template('upload_marks.html',
                                   students=students,
                                   subject=subject,
                                   exam_name=exam_name,
                                   class_id=class_id,
                                   section_id=section_id,
                                   existing_marks=existing_marks)

    return render_template('teacher_marks.html', classes=classes, subjects=subjects)


@app.route('/teacher/marks/save', methods=['POST'])
@login_required
@require_role('teacher')
def save_marks():
    class_id = request.form.get('class_id')
    section_id = request.form.get('section_id')
    subject_id = request.form.get('subject_id')
    exam_name = request.form.get('exam_name')

    students = Student.query.filter_by(class_id=class_id, section_id=section_id).all()
    for student in students:
        marks = request.form.get(f'marks_{student.id}', '')
        total_marks = request.form.get(f'total_marks_{student.id}', 100)

        if marks != '':
            marks = float(marks)
            total_marks = float(total_marks)
            grade = calculate_grade(marks, total_marks)

            existing = Result.query.filter_by(
                student_id=student.id,
                subject_id=subject_id,
                exam_name=exam_name
            ).first()

            if existing:
                existing.marks_obtained = marks
                existing.total_marks = total_marks
                existing.grade = grade
            else:
                db.session.add(Result(
                    student_id=student.id,
                    subject_id=subject_id,
                    exam_name=exam_name,
                    marks_obtained=marks,
                    total_marks=total_marks,
                    grade=grade,
                    uploaded_by=current_user.id
                ))

    db.session.commit()
    flash('Marks saved successfully!', 'success')
    return redirect(url_for('teacher_marks'))


# ============================================
# ROUTES - STUDENT DASHBOARD
# ============================================

@app.route('/student/dashboard')
@login_required
@require_role('student')
def student_dashboard():
    student = Student.query.get(current_user.id)
    attendance_pct = get_attendance_percentage(current_user.id)
    notices = Notice.query.filter(
        db.or_(
            Notice.target_audience == 'all',
            Notice.target_audience == 'students'
        ),
        Notice.is_active == True
    ).order_by(Notice.created_at.desc()).limit(5).all()
    results = Result.query.filter_by(student_id=current_user.id).order_by(
        Result.created_at.desc()
    ).limit(5).all()

    return render_template('student_dashboard.html',
                           student=student,
                           attendance_pct=attendance_pct,
                           notices=notices,
                           results=results)


@app.route('/student/profile')
@login_required
@require_role('student')
def student_profile():
    student = Student.query.get(current_user.id)
    return render_template('student_profile.html', student=student)


@app.route('/student/attendance')
@login_required
@require_role('student')
def student_attendance():
    attendance_records = Attendance.query.filter_by(
        student_id=current_user.id
    ).order_by(Attendance.date.desc()).all()

    total_days = len(attendance_records)
    present_days = sum(1 for a in attendance_records if a.status == 'present')
    absent_days = sum(1 for a in attendance_records if a.status == 'absent')
    late_days = sum(1 for a in attendance_records if a.status == 'late')
    attendance_pct = (present_days / total_days * 100) if total_days > 0 else 100

    return render_template('student_attendance.html',
                           attendance_records=attendance_records,
                           total_days=total_days,
                           present_days=present_days,
                           absent_days=absent_days,
                           late_days=late_days,
                           attendance_pct=attendance_pct)


@app.route('/student/results')
@login_required
@require_role('student')
def student_results():
    results = Result.query.filter_by(student_id=current_user.id).order_by(
        Result.exam_name,
        Result.created_at.desc()
    ).all()

    exams = {}
    for result in results:
        exams.setdefault(result.exam_name, []).append(result)

    return render_template('student_results.html', exams=exams)


@app.route('/student/notices')
@login_required
@require_role('student')
def student_notices():
    notices = Notice.query.filter(
        db.or_(
            Notice.target_audience == 'all',
            Notice.target_audience == 'students'
        ),
        Notice.is_active == True
    ).order_by(Notice.created_at.desc()).all()
    return render_template('student_notices.html', notices=notices)


@app.route('/student/timetable')
@login_required
@require_role('student')
def student_timetable():
    student = Student.query.get(current_user.id)

    if student.class_id and student.section_id:
        timetable = Timetable.query.filter_by(
            class_id=student.class_id,
            section_id=student.section_id
        ).order_by(Timetable.day_of_week, Timetable.start_time).all()

        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday']
        schedule = {day: [] for day in days}
        for entry in timetable:
            if entry.day_of_week in schedule:
                schedule[entry.day_of_week].append(entry)
    else:
        schedule = {}

    return render_template('student_timetable.html', schedule=schedule, student=student)


# ============================================
# API ROUTES (Protected)
# ============================================

@app.route('/api/get-sections/<int:class_id>')
@login_required
def get_sections(class_id):
    """Get sections for a class (AJAX)"""
    sections = Section.query.filter_by(class_id=class_id).all()
    return jsonify([{'id': s.id, 'name': s.section_name} for s in sections])


@app.route('/api/get-students/<int:class_id>')
@login_required
@require_role('admin', 'teacher')
def get_students(class_id):
    """Get students for a class (AJAX) - Admin & Teachers only"""
    section_id = request.args.get('section_id')
    query = Student.query.filter_by(class_id=class_id)
    if section_id:
        query = query.filter_by(section_id=section_id)
    students = query.order_by(Student.roll_number).all()
    return jsonify([{
        'id': s.id,
        'name': s.full_name,
        'roll_number': s.roll_number
    } for s in students])


# ============================================
# ERROR HANDLERS
# ============================================

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500


# ============================================
# DATABASE INITIALIZATION
# ============================================

def init_db():
    """Initialize database with default data"""
    with app.app_context():
        db.create_all()

        if not Admin.query.filter_by(username='admin').first():
            admin = Admin(
                username='admin',
                email='admin@schoolportal.com',
                full_name='System Administrator',
                phone='1234567890'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("Default admin created: username='admin', password='admin123'")

        if Class.query.count() == 0:
            classes = ['Grade 1', 'Grade 2', 'Grade 3', 'Grade 4', 'Grade 5',
                       'Grade 6', 'Grade 7', 'Grade 8', 'Grade 9', 'Grade 10']
            for class_name in classes:
                db.session.add(Class(class_name=class_name))
            db.session.commit()
            print("Default classes created")

        if Subject.query.count() == 0:
            subjects = [
                ('Mathematics', 'MATH'),
                ('Science', 'SCI'),
                ('English', 'ENG'),
                ('History', 'HIST'),
                ('Geography', 'GEO'),
                ('Computer Science', 'CS'),
                ('Physics', 'PHY'),
                ('Chemistry', 'CHEM'),
                ('Biology', 'BIO')
            ]
            for name, code in subjects:
                db.session.add(Subject(subject_name=name, subject_code=code))
            db.session.commit()
            print("Default subjects created")

        if not SchoolInfo.query.first():
            school = SchoolInfo(
                school_name='My School Portal',
                address='123 Education Street, Learning City',
                phone='+1 234 567 8900',
                email='info@schoolportal.com',
                website='www.schoolportal.com',
                principal_name='Principal Name',
                established_year=2024
            )
            db.session.add(school)
            db.session.commit()
            print("Default school info created")


# ============================================
# MAIN ENTRY POINT
# ============================================

if __name__ == '__main__':
    init_db()
    debug_mode = os.environ.get('FLASK_DEBUG', 'False').lower() == 'true'
    app.run(debug=debug_mode, host='0.0.0.0', port=5000)