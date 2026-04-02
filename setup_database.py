"""
setup_database.py
Creates the clinic SQLite database schema and inserts realistic dummy data.
Run: python setup_database.py
Output: clinic.db
"""

import sqlite3
import random
from datetime import datetime, timedelta, date

DB_PATH = "clinic.db"

# ─── Seed data pools ────────────────────────────────────────────────────────

FIRST_NAMES = [
    "Aarav", "Arjun", "Vikram", "Rohan", "Karan", "Aditya", "Rahul", "Suresh",
    "Priya", "Ananya", "Divya", "Meera", "Sneha", "Kavya", "Pooja", "Lakshmi",
    "David", "Michael", "James", "Robert", "Sarah", "Emily", "Jessica", "Ashley",
    "Mohammed", "Ali", "Hassan", "Fatima", "Zara", "Amira", "Omar", "Yusuf",
    "Chen", "Wei", "Ling", "Hui", "Min", "Jing", "Fang", "Xiu",
    "Carlos", "Miguel", "Sofia", "Isabella", "Diego", "Lucia", "Pedro", "Maria",
    "Ravi", "Sanjay", "Deepak", "Nisha", "Sunita", "Geeta", "Amit", "Rajesh",
]

LAST_NAMES = [
    "Sharma", "Patel", "Singh", "Kumar", "Gupta", "Mehta", "Joshi", "Verma",
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Davis", "Miller", "Wilson",
    "Khan", "Ahmed", "Ali", "Hassan", "Hussein", "Rahman", "Islam", "Malik",
    "Wang", "Li", "Zhang", "Liu", "Chen", "Yang", "Huang", "Zhou",
    "Garcia", "Rodriguez", "Martinez", "Lopez", "Gonzalez", "Hernandez", "Perez",
    "Reddy", "Nair", "Iyer", "Pillai", "Rao", "Menon", "Krishnan", "Bose",
]

CITIES = [
    "Mumbai", "Delhi", "Bangalore", "Chennai", "Hyderabad",
    "Pune", "Kolkata", "Ahmedabad", "Jaipur", "Surat"
]

SPECIALIZATIONS = [
    "Dermatology", "Cardiology", "Orthopedics", "General", "Pediatrics"
]

DOCTORS = [
    ("Dr. Anil Sharma",      "Dermatology",  "Skin & Hair"),
    ("Dr. Priya Mehta",      "Dermatology",  "Skin & Hair"),
    ("Dr. Rajesh Gupta",     "Dermatology",  "Skin & Hair"),
    ("Dr. Sunita Verma",     "Cardiology",   "Heart Care"),
    ("Dr. Vikram Patel",     "Cardiology",   "Heart Care"),
    ("Dr. Kavita Iyer",      "Cardiology",   "Heart Care"),
    ("Dr. Ravi Kumar",       "Orthopedics",  "Bone & Joint"),
    ("Dr. Deepak Singh",     "Orthopedics",  "Bone & Joint"),
    ("Dr. Meena Nair",       "Orthopedics",  "Bone & Joint"),
    ("Dr. Suresh Reddy",     "General",      "General Medicine"),
    ("Dr. Ananya Rao",       "General",      "General Medicine"),
    ("Dr. Arjun Krishnan",   "General",      "General Medicine"),
    ("Dr. Fatima Khan",      "Pediatrics",   "Child Health"),
    ("Dr. Mohammed Ali",     "Pediatrics",   "Child Health"),
    ("Dr. Sofia Menon",      "Pediatrics",   "Child Health"),
]

TREATMENT_NAMES = {
    "Dermatology":  ["Acne Treatment", "Skin Biopsy", "Chemical Peel",
                     "Laser Therapy", "Eczema Consultation"],
    "Cardiology":   ["ECG", "Echocardiogram", "Stress Test",
                     "Angioplasty", "Holter Monitor"],
    "Orthopedics":  ["X-Ray", "MRI Scan", "Physiotherapy",
                     "Joint Injection", "Fracture Management"],
    "General":      ["Blood Test", "Routine Checkup", "Vaccination",
                     "Diabetes Screening", "Thyroid Test"],
    "Pediatrics":   ["Growth Assessment", "Immunization", "Fever Consultation",
                     "Nutrition Counseling", "Developmental Screening"],
}

APPOINTMENT_STATUSES = ["Scheduled", "Completed", "Cancelled", "No-Show"]
INVOICE_STATUSES = ["Paid", "Pending", "Overdue"]


# ─── Helpers ────────────────────────────────────────────────────────────────

def random_date(start_days_ago: int, end_days_ago: int = 0) -> date:
    delta = random.randint(end_days_ago, start_days_ago)
    return (datetime.today() - timedelta(days=delta)).date()


def random_phone() -> str | None:
    if random.random() < 0.15:
        return None
    return f"+91-{random.randint(70000,99999):05d}{random.randint(10000,99999):05d}"


def random_email(first: str, last: str) -> str | None:
    if random.random() < 0.2:
        return None
    domains = ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com"]
    return f"{first.lower()}.{last.lower()}{random.randint(1,99)}@{random.choice(domains)}"


# ─── Schema ─────────────────────────────────────────────────────────────────

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS patients (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name      TEXT NOT NULL,
    last_name       TEXT NOT NULL,
    email           TEXT,
    phone           TEXT,
    date_of_birth   DATE,
    gender          TEXT,
    city            TEXT,
    registered_date DATE
);

CREATE TABLE IF NOT EXISTS doctors (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    specialization  TEXT,
    department      TEXT,
    phone           TEXT
);

CREATE TABLE IF NOT EXISTS appointments (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id        INTEGER,
    doctor_id         INTEGER,
    appointment_date  DATETIME,
    status            TEXT,
    notes             TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(id),
    FOREIGN KEY (doctor_id)  REFERENCES doctors(id)
);

CREATE TABLE IF NOT EXISTS treatments (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id    INTEGER,
    treatment_name    TEXT,
    cost              REAL,
    duration_minutes  INTEGER,
    FOREIGN KEY (appointment_id) REFERENCES appointments(id)
);

CREATE TABLE IF NOT EXISTS invoices (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id    INTEGER,
    invoice_date  DATE,
    total_amount  REAL,
    paid_amount   REAL,
    status        TEXT,
    FOREIGN KEY (patient_id) REFERENCES patients(id)
);
"""


# ─── Insertion ──────────────────────────────────────────────────────────────

def insert_doctors(cur):
    for name, spec, dept in DOCTORS:
        cur.execute(
            "INSERT INTO doctors (name, specialization, department, phone) VALUES (?,?,?,?)",
            (name, spec, dept, random_phone()),
        )
    print(f"  ✓ Inserted {len(DOCTORS)} doctors")
    return list(range(1, len(DOCTORS) + 1))


def insert_patients(cur, n=200):
    genders = ["M", "F"]
    for i in range(n):
        first = random.choice(FIRST_NAMES)
        last  = random.choice(LAST_NAMES)
        dob   = random_date(365 * 60, 365 * 18)  # 18–60 years old
        cur.execute(
            """INSERT INTO patients
               (first_name, last_name, email, phone, date_of_birth, gender, city, registered_date)
               VALUES (?,?,?,?,?,?,?,?)""",
            (
                first, last,
                random_email(first, last),
                random_phone(),
                dob,
                random.choice(genders),
                random.choice(CITIES),
                random_date(365),
            ),
        )
    print(f"  ✓ Inserted {n} patients")
    return list(range(1, n + 1))


def insert_appointments(cur, patient_ids, doctor_ids, n=500):
    """
    Make appointments realistic:
    - ~30% of patients are repeat visitors (3–8 appointments)
    - Remaining patients have 1–2 appointments
    - Some doctors busier than others (weighted selection)
    """
    notes_pool = [
        "Follow-up required", "Patient reports improvement",
        "Referred to specialist", "Prescribed medication",
        None, None, None,  # ~40% NULL notes
    ]

    # Busy doctors get 3× more appointments
    busy_doctors = doctor_ids[:5]
    doctor_weights = [3 if d in busy_doctors else 1 for d in doctor_ids]

    appointment_data = []
    # Repeat patients (30%)
    repeat_patients = random.sample(patient_ids, k=int(len(patient_ids) * 0.30))
    for pid in repeat_patients:
        for _ in range(random.randint(3, 8)):
            appointment_data.append(pid)

    # Fill the rest up to n
    remaining = n - len(appointment_data)
    if remaining > 0:
        others = [p for p in patient_ids if p not in repeat_patients]
        appointment_data += random.choices(others, k=remaining)

    random.shuffle(appointment_data)
    appointment_data = appointment_data[:n]

    status_weights = [10, 60, 20, 10]  # Scheduled, Completed, Cancelled, No-Show
    appt_ids = []
    for pid in appointment_data:
        did   = random.choices(doctor_ids, weights=doctor_weights)[0]
        appt_dt = datetime.today() - timedelta(
            days=random.randint(0, 365),
            hours=random.randint(8, 17),
            minutes=random.choice([0, 15, 30, 45]),
        )
        status = random.choices(APPOINTMENT_STATUSES, weights=status_weights)[0]
        cur.execute(
            """INSERT INTO appointments (patient_id, doctor_id, appointment_date, status, notes)
               VALUES (?,?,?,?,?)""",
            (pid, did, appt_dt.strftime("%Y-%m-%d %H:%M:%S"),
             status, random.choice(notes_pool)),
        )
        appt_ids.append((cur.lastrowid, pid, did, status))

    print(f"  ✓ Inserted {n} appointments")
    return appt_ids


def insert_treatments(cur, appt_ids, n=350):
    """Only completed appointments get treatments."""
    completed = [(aid, pid, did) for aid, pid, did, s in appt_ids if s == "Completed"]
    if len(completed) > n:
        completed = random.sample(completed, n)

    # Get doctor → specialization map
    cur.execute("SELECT id, specialization FROM doctors")
    doc_spec = {row[0]: row[1] for row in cur.fetchall()}

    count = 0
    for aid, pid, did in completed:
        spec    = doc_spec.get(did, "General")
        t_name  = random.choice(TREATMENT_NAMES.get(spec, TREATMENT_NAMES["General"]))
        cost    = round(random.uniform(50, 5000), 2)
        dur     = random.randint(15, 120)
        cur.execute(
            """INSERT INTO treatments (appointment_id, treatment_name, cost, duration_minutes)
               VALUES (?,?,?,?)""",
            (aid, t_name, cost, dur),
        )
        count += 1

    print(f"  ✓ Inserted {count} treatments")


def insert_invoices(cur, patient_ids, n=300):
    selected = random.choices(patient_ids, k=n)
    status_weights = [50, 30, 20]  # Paid, Pending, Overdue

    for pid in selected:
        total   = round(random.uniform(100, 8000), 2)
        status  = random.choices(INVOICE_STATUSES, weights=status_weights)[0]
        inv_date = random_date(365)

        if status == "Paid":
            paid = total
        elif status == "Pending":
            paid = round(random.uniform(0, total * 0.5), 2)
        else:  # Overdue
            paid = round(random.uniform(0, total * 0.3), 2)

        cur.execute(
            """INSERT INTO invoices (patient_id, invoice_date, total_amount, paid_amount, status)
               VALUES (?,?,?,?,?)""",
            (pid, inv_date, total, paid, status),
        )

    print(f"  ✓ Inserted {n} invoices")


# ─── Main ────────────────────────────────────────────────────────────────────

def main():
    import os
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"Removed existing {DB_PATH}")

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()
    cur.executescript(SCHEMA_SQL)
    conn.commit()
    print("✓ Schema created\n Inserting data...")

    doctor_ids = insert_doctors(cur)
    patient_ids = insert_patients(cur, n=200)
    appt_ids = insert_appointments(cur, patient_ids, doctor_ids, n=500)
    insert_treatments(cur, appt_ids, n=350)
    insert_invoices(cur, patient_ids, n=300)

    conn.commit()
    conn.close()

    # Summary
    conn2 = sqlite3.connect(DB_PATH)
    c = conn2.cursor()
    p  = c.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    d  = c.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
    a  = c.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
    t  = c.execute("SELECT COUNT(*) FROM treatments").fetchone()[0]
    i  = c.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    conn2.close()

    print(f"""
╔══════════════════════════════════════════╗
║         clinic.db — Summary             ║
╠══════════════════════════════════════════╣
║  Patients     : {p:<25}║
║  Doctors      : {d:<25}║
║  Appointments : {a:<25}║
║  Treatments   : {t:<25}║
║  Invoices     : {i:<25}║
╚══════════════════════════════════════════╝
    """)


if __name__ == "__main__":
    main()
