
from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = "attendease_secret_key_2026"

DATABASE = os.path.join("database", "attendease.db")


# ---------------- DATABASE ----------------

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    os.makedirs("database", exist_ok=True)

    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_name TEXT NOT NULL,
            subject_code TEXT UNIQUE NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            status TEXT NOT NULL,
            UNIQUE(student_id, subject_id, date),
            FOREIGN KEY(student_id) REFERENCES users(id),
            FOREIGN KEY(subject_id) REFERENCES subjects(id)
        )
    """)

    # Default admin account
    cur.execute(
        "SELECT id FROM users WHERE username = ?",
        ("admin",)
    )

    if not cur.fetchone():
        cur.execute("""
            INSERT INTO users (name, username, password, role)
            VALUES (?, ?, ?, ?)
        """, (
            "Administrator",
            "admin",
            generate_password_hash("admin123"),
            "admin"
        ))

    # Sample student
    cur.execute(
        "SELECT id FROM users WHERE username = ?",
        ("student1",)
    )

    if not cur.fetchone():
        cur.execute("""
            INSERT INTO users (name, username, password, role)
            VALUES (?, ?, ?, ?)
        """, (
            "Sample Student",
            "student1",
            generate_password_hash("student123"),
            "student"
        ))

    conn.commit()
    conn.close()


# ---------------- LOGIN PROTECTION ----------------

def login_required(role=None):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))

            if role and session.get("role") != role:
                flash("You are not authorized to access this page.")
                return redirect(url_for("dashboard"))

            return func(*args, **kwargs)
        return wrapper
    return decorator


# ---------------- HOME & LOGIN ----------------

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.")

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not username or not password:
            flash("All fields are required.")
        elif password != confirm_password:
            flash("Passwords do not match.")
        else:
            conn = get_db()
            try:
                conn.execute(
                    """
                    INSERT INTO users (name, username, password, role)
                    VALUES (?, ?, ?, 'student')
                    """,
                    (name, username, generate_password_hash(password)),
                )
                conn.commit()
                flash("Account created successfully! Please sign in.")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("Username already exists. Please choose another.")
            finally:
                conn.close()

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
@login_required()
def dashboard():
    if session["role"] == "admin":
        return redirect(url_for("admin_dashboard"))

    return redirect(url_for("student_dashboard"))


@app.route("/admin")
@login_required("admin")
def admin_dashboard():
    conn = get_db()

    total_students = conn.execute(
        "SELECT COUNT(*) FROM users WHERE role='student'"
    ).fetchone()[0]

    total_subjects = conn.execute(
        "SELECT COUNT(*) FROM subjects"
    ).fetchone()[0]

    total_attendance = conn.execute(
        "SELECT COUNT(*) FROM attendance"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_students=total_students,
        total_subjects=total_subjects,
        total_attendance=total_attendance
    )


@app.route("/student")
@login_required("student")
def student_dashboard():
    conn = get_db()

    subjects = conn.execute("""
        SELECT s.id, s.subject_name, s.subject_code,
        COUNT(a.id) AS total_classes,
        SUM(CASE WHEN a.status='Present' THEN 1 ELSE 0 END) AS present_classes
        FROM subjects s
        LEFT JOIN attendance a
        ON s.id = a.subject_id AND a.student_id = ?
        GROUP BY s.id
    """, (session["user_id"],)).fetchall()

    results = []
    for subject in subjects:
        total = subject["total_classes"]
        present = subject["present_classes"] or 0
        percentage = (present / total * 100) if total else 0

        results.append({
            "subject_name": subject["subject_name"],
            "subject_code": subject["subject_code"],
            "total_classes": total,
            "present_classes": present,
            "percentage": round(percentage, 2),
            "shortage": percentage < 75
        })

    conn.close()

    return render_template(
        "student_dashboard.html",
        subjects=results
    )


# ---------------- STUDENT MANAGEMENT ----------------

@app.route("/students", methods=["GET", "POST"])
@login_required("admin")
def manage_students():
    conn = get_db()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if name and username and password:
            try:
                conn.execute("""
                    INSERT INTO users (name, username, password, role)
                    VALUES (?, ?, ?, 'student')
                """, (
                    name,
                    username,
                    generate_password_hash(password)
                ))
                conn.commit()
                flash("Student added successfully.")
            except sqlite3.IntegrityError:
                flash("Username already exists.")
        else:
            flash("Please fill all student details.")

    students = conn.execute(
        "SELECT id, name, username FROM users WHERE role='student'"
    ).fetchall()

    conn.close()

    return render_template(
        "manage_students.html",
        students=students
    )


@app.route("/students/delete/<int:student_id>", methods=["POST"])
@login_required("admin")
def delete_student(student_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM attendance WHERE student_id = ?",
        (student_id,)
    )

    conn.execute("""
        DELETE FROM users
        WHERE id = ? AND role = 'student'
    """, (student_id,))

    conn.commit()
    conn.close()

    flash("Student deleted.")
    return redirect(url_for("manage_students"))


# ---------------- SUBJECT MANAGEMENT ----------------

@app.route("/subjects", methods=["GET", "POST"])
@login_required("admin")
def manage_subjects():
    conn = get_db()

    if request.method == "POST":
        name = request.form.get("subject_name", "").strip()
        code = request.form.get("subject_code", "").strip()

        if name and code:
            try:
                conn.execute("""
                    INSERT INTO subjects (subject_name, subject_code)
                    VALUES (?, ?)
                """, (name, code))
                conn.commit()
                flash("Subject added successfully.")
            except sqlite3.IntegrityError:
                flash("Subject code already exists.")
        else:
            flash("Please enter subject name and code.")

    subjects = conn.execute(
        "SELECT * FROM subjects"
    ).fetchall()

    conn.close()

    return render_template(
        "manage_subjects.html",
        subjects=subjects
    )


@app.route("/subjects/delete/<int:subject_id>", methods=["POST"])
@login_required("admin")
def delete_subject(subject_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM attendance WHERE subject_id = ?",
        (subject_id,)
    )

    conn.execute(
        "DELETE FROM subjects WHERE id = ?",
        (subject_id,)
    )

    conn.commit()
    conn.close()

    flash("Subject deleted.")
    return redirect(url_for("manage_subjects"))


# ---------------- MARK ATTENDANCE ----------------

@app.route("/attendance/mark", methods=["GET", "POST"])
@login_required("admin")
def mark_attendance():
    conn = get_db()

    students = conn.execute(
        "SELECT id, name FROM users WHERE role='student'"
    ).fetchall()

    subjects = conn.execute(
        "SELECT * FROM subjects"
    ).fetchall()

    if request.method == "POST":
        student_id = request.form.get("student_id")
        subject_id = request.form.get("subject_id")
        date = request.form.get("date")
        status = request.form.get("status")

        if not all([student_id, subject_id, date]) or status not in ["Present", "Absent"]:
            flash("Please provide valid attendance details.")
        else:
            try:
                conn.execute("""
                    INSERT INTO attendance
                    (student_id, subject_id, date, status)
                    VALUES (?, ?, ?, ?)
                """, (student_id, subject_id, date, status))

                conn.commit()
                flash("Attendance marked successfully.")

            except sqlite3.IntegrityError:
                flash("Attendance already marked for this student, subject and date.")

    conn.close()

    return render_template(
        "mark_attendance.html",
        students=students,
        subjects=subjects
    )


# ---------------- ATTENDANCE RECORDS ----------------

@app.route("/attendance/records")
@login_required()
def attendance_records():
    conn = get_db()

    if session["role"] == "admin":
        records = conn.execute("""
            SELECT attendance.*, users.name AS student_name,
            subjects.subject_name
            FROM attendance
            JOIN users ON attendance.student_id = users.id
            JOIN subjects ON attendance.subject_id = subjects.id
            ORDER BY attendance.date DESC
        """).fetchall()
    else:
        records = conn.execute("""
            SELECT attendance.*, users.name AS student_name,
            subjects.subject_name
            FROM attendance
            JOIN users ON attendance.student_id = users.id
            JOIN subjects ON attendance.subject_id = subjects.id
            WHERE attendance.student_id = ?
            ORDER BY attendance.date DESC
        """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
        "attendance_records.html",
        records=records
    )


# ---------------- REPORTS ----------------

@app.route("/reports")
@login_required("admin")
def reports():
    conn = get_db()

    records = conn.execute("""
        SELECT users.name AS student_name,
        subjects.subject_name,
        COUNT(attendance.id) AS total_classes,
        SUM(CASE WHEN attendance.status='Present' THEN 1 ELSE 0 END)
        AS present_classes
        FROM attendance
        JOIN users ON attendance.student_id = users.id
        JOIN subjects ON attendance.subject_id = subjects.id
        GROUP BY users.id, subjects.id
    """).fetchall()

    report_data = []

    for record in records:
        total = record["total_classes"]
        present = record["present_classes"] or 0
        percentage = (present / total * 100) if total else 0

        report_data.append({
            "student_name": record["student_name"],
            "subject_name": record["subject_name"],
            "total_classes": total,
            "present_classes": present,
            "percentage": round(percentage, 2),
            "shortage": percentage < 75
        })

    conn.close()

    return render_template(
        "reports.html",
        reports=report_data
    )


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)
