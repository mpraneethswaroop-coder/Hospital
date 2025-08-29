from flask import Flask, request, render_template, redirect
import mysql.connector
from datetime import datetime, time

app = Flask(__name__)

# --- MySQL Connection ---
def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="your_password",
        database="hospital_db"
    )

# --- Init DB ---
def init_db():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS doctors (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(50),
        department VARCHAR(50)
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS patients (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(50),
        phone VARCHAR(20)
    )""")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS appointments (
        id INT AUTO_INCREMENT PRIMARY KEY,
        doctor_id INT,
        patient_id INT,
        date DATE,
        time TIME,
        FOREIGN KEY (doctor_id) REFERENCES doctors(id),
        FOREIGN KEY (patient_id) REFERENCES patients(id)
    )""")

    db.commit()
    cursor.close()
    db.close()

# --- Seed Doctors ---
def seed_data():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) AS cnt FROM doctors")
    if cursor.fetchone()["cnt"] == 0:
        cursor.execute("INSERT INTO doctors (name, department) VALUES ('Dr. Alice', 'Cardiology')")
        cursor.execute("INSERT INTO doctors (name, department) VALUES ('Dr. Bob', 'Dermatology')")
        db.commit()
    cursor.close()
    db.close()

# --- Routes ---
@app.route("/")
def home():
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM doctors")
    doctors = cursor.fetchall()

    cursor.execute("""
        SELECT a.id, a.date, a.time, d.name AS doctor, p.name AS patient,
               p.name AS patient_name, p.phone, a.doctor_id, p.id as patient_id
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN patients p ON a.patient_id = p.id
        ORDER BY a.date, a.time
    """)
    appointments = cursor.fetchall()

    cursor.close()
    db.close()
    return render_template("index.html", doctors=doctors, appointments=appointments, edit=False)

@app.route("/submit_appointment", methods=["POST"])
def submit_appointment():
    return handle_appointment(None)

@app.route("/edit_appointment/<int:appt_id>")
def edit_appointment(appt_id):
    db = get_db()
    cursor = db.cursor(dictionary=True)

    cursor.execute("SELECT * FROM doctors")
    doctors = cursor.fetchall()

    cursor.execute("""
        SELECT a.*, d.name as doctor, p.name as patient_name, p.phone, p.id as patient_id
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN patients p ON a.patient_id = p.id
        WHERE a.id=%s
    """, (appt_id,))
    appointment = cursor.fetchone()

    cursor.execute("""
        SELECT a.id, a.date, a.time, d.name AS doctor, p.name AS patient,
               p.name AS patient_name, p.phone, a.doctor_id, p.id as patient_id
        FROM appointments a
        JOIN doctors d ON a.doctor_id = d.id
        JOIN patients p ON a.patient_id = p.id
        ORDER BY a.date, a.time
    """)
    appointments = cursor.fetchall()

    cursor.close()
    db.close()
    return render_template("index.html", doctors=doctors, appointments=appointments, edit=True, appointment=appointment)

@app.route("/update_appointment/<int:appt_id>", methods=["POST"])
def update_appointment(appt_id):
    return handle_appointment(appt_id)

@app.route("/delete_appointment/<int:appt_id>")
def delete_appointment(appt_id):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM appointments WHERE id=%s", (appt_id,))
    db.commit()
    cursor.close()
    db.close()
    return redirect("/")

# --- Helper for Insert/Update ---
def handle_appointment(appt_id=None):
    patient_name = request.form["patient_name"]
    phone = request.form["phone"]
    doctor_id = request.form["doctor_id"]
    date_str = request.form["date"]
    time_str = request.form["time"]

    appt_time = datetime.strptime(time_str, "%H:%M").time()

    if not (time(9, 0) <= appt_time <= time(17, 0)):
        return "❌ Out of clinic hours (09:00–17:00)."

    if appt_time.minute not in (0, 30):
        return "❌ Appointments must be on 30-minute slots."

    db = get_db()
    cursor = db.cursor(dictionary=True)

    # Insert/find patient
    cursor.execute("SELECT id FROM patients WHERE name=%s AND phone=%s", (patient_name, phone))
    patient = cursor.fetchone()
    if patient:
        patient_id = patient["id"]
    else:
        cursor.execute("INSERT INTO patients (name, phone) VALUES (%s, %s)", (patient_name, phone))
        db.commit()
        patient_id = cursor.lastrowid

    # Conflict check
    cursor.execute("""
        SELECT * FROM appointments
        WHERE doctor_id=%s AND date=%s AND time=%s AND (%s IS NULL OR id!=%s)
    """, (doctor_id, date_str, time_str, appt_id, appt_id))
    if cursor.fetchone():
        cursor.close()
        db.close()
        return "❌ Doctor already booked at this time."

    if appt_id:  # update
        cursor.execute("""
            UPDATE appointments
            SET doctor_id=%s, patient_id=%s, date=%s, time=%s
            WHERE id=%s
        """, (doctor_id, patient_id, date_str, time_str, appt_id))
    else:  # insert
        cursor.execute("""
            INSERT INTO appointments (doctor_id, patient_id, date, time)
            VALUES (%s, %s, %s, %s)
        """, (doctor_id, patient_id, date_str, time_str))

    db.commit()
    cursor.close()
    db.close()
    return redirect("/")

if __name__ == "__main__":
    init_db()
    seed_data()
    app.run(host="0.0.0.0", port=5000, debug=True)
