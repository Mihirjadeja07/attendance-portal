from flask import Flask, render_template, request, redirect, session, send_file
import sqlite3
import smtplib
from datetime import date
import pandas as pd
import os

app = Flask(__name__)
app.secret_key = "attendance_secret_key"

# ================= DATABASE =================
def get_db():
    return sqlite3.connect("attendance.db")

def init_db():
    con = get_db()
    cur = con.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        password TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT,
        status TEXT,
        date TEXT
    )
    """)

    con.commit()
    con.close()

init_db()

# ================= EMAIL (ENV VARIABLES) =================
def send_email(to_email, status, percentage):
    sender_email = os.getenv("EMAIL_USER")
    app_password = os.getenv("EMAIL_PASS")

    if not sender_email or not app_password:
        return

    subject = "Attendance Update"
    body = f"""
Attendance Status: {status}
Attendance Percentage: {percentage}%
"""

    message = f"Subject: {subject}\n\n{body}"

    try:
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(sender_email, app_password)
        server.sendmail(sender_email, to_email, message)
        server.quit()
    except:
        pass

# ================= MAIN PAGE (LOGIN + REGISTER) =================
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        action = request.form["action"]

        # ---------- STUDENT REGISTRATION ----------
        if action == "register":
            con = get_db()
            cur = con.cursor()
            try:
                cur.execute(
                    "INSERT INTO students (email, password) VALUES (?,?)",
                    (email, password)
                )
                con.commit()
            except:
                pass
            con.close()
            return redirect("/")

        # ---------- ADMIN LOGIN ----------
        if email == "admin@gmail.com" and password == "admin":
            session.clear()
            session["admin"] = True
            return redirect("/admin")

        # ---------- STUDENT LOGIN ----------
        con = get_db()
        cur = con.cursor()
        cur.execute(
            "SELECT * FROM students WHERE email=? AND password=?",
            (email, password)
        )
        student = cur.fetchone()
        con.close()

        if student:
            session.clear()
            session["student"] = email
            return redirect("/student")

    return render_template("login.html")

# ================= ADMIN PANEL =================
@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not session.get("admin"):
        return redirect("/")

    con = get_db()
    cur = con.cursor()

    # Mark attendance
    if request.method == "POST":
        email = request.form["email"]
        status = request.form["status"]
        today = str(date.today())

        cur.execute(
            "INSERT INTO attendance (email, status, date) VALUES (?,?,?)",
            (email, status, today)
        )
        con.commit()

        # Calculate percentage
        cur.execute("SELECT COUNT(*) FROM attendance WHERE email=?", (email,))
        total = cur.fetchone()[0]

        cur.execute(
            "SELECT COUNT(*) FROM attendance WHERE email=? AND status='Present'",
            (email,)
        )
        present_count = cur.fetchone()[0]

        percentage = round((present_count / total) * 100, 2)
        send_email(email, status, percentage)

    # Analytics
    cur.execute("SELECT COUNT(*) FROM students")
    total_students = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM attendance WHERE status='Present'")
    present = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM attendance WHERE status='Absent'")
    absent = cur.fetchone()[0]

    con.close()

    return render_template(
        "admin.html",
        total_students=total_students,
        present=present,
        absent=absent
    )

# ================= STUDENT DASHBOARD =================
@app.route("/student")
def student():
    email = session.get("student")
    if not email:
        return redirect("/")

    con = get_db()
    cur = con.cursor()

    cur.execute("SELECT status FROM attendance WHERE email=?", (email,))
    records = cur.fetchall()

    total = len(records)
    present = sum(1 for r in records if r[0] == "Present")
    absent = total - present
    percent = round((present / total) * 100, 2) if total else 0

    con.close()

    return render_template(
        "student.html",
        total=total,
        present=present,
        absent=absent,
        percent=percent
    )

# ================= EXPORT TO EXCEL =================
@app.route("/export")
def export():
    if not session.get("admin"):
        return redirect("/")

    con = get_db()
    df = pd.read_sql("SELECT * FROM attendance", con)
    con.close()

    file_name = "attendance_report.xlsx"
    df.to_excel(file_name, index=False)

    return send_file(file_name, as_attachment=True)

# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ================= RUN (LOCAL + LIVE) =================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
