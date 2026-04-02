"""
vanna_setup.py
NL2SQL engine using Groq directly for SQL generation + SQLite for execution.

Why direct approach (not Vanna Agent tool-calling):
  Groq's llama model generates tool calls in XML format instead of JSON,
  causing 400 BadRequestError when using Vanna's Agent tool registry.
  Direct prompting is 100% reliable and produces better SQL.

Usage:
    from vanna_setup import NL2SQLEngine
    engine = NL2SQLEngine()
    result = await engine.ask("How many patients do we have?")
"""

import os
import re
import sqlite3
import json
import asyncio
from typing import Optional
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

DB_PATH = os.getenv("DB_PATH", "clinic.db")

# ─── Full database schema sent to LLM as context ────────────────────────────

DB_SCHEMA = """
You are an expert SQL assistant for a clinic management SQLite database.

DATABASE SCHEMA:
================

TABLE: patients
  id              INTEGER PRIMARY KEY AUTOINCREMENT
  first_name      TEXT NOT NULL
  last_name       TEXT NOT NULL
  email           TEXT (nullable)
  phone           TEXT (nullable)
  date_of_birth   DATE
  gender          TEXT  -- 'M' or 'F'
  city            TEXT
  registered_date DATE

TABLE: doctors
  id              INTEGER PRIMARY KEY AUTOINCREMENT
  name            TEXT NOT NULL
  specialization  TEXT  -- Dermatology, Cardiology, Orthopedics, General, Pediatrics
  department      TEXT
  phone           TEXT

TABLE: appointments
  id                INTEGER PRIMARY KEY AUTOINCREMENT
  patient_id        INTEGER  -- FK -> patients.id
  doctor_id         INTEGER  -- FK -> doctors.id
  appointment_date  DATETIME
  status            TEXT  -- 'Scheduled', 'Completed', 'Cancelled', 'No-Show'
  notes             TEXT (nullable)

TABLE: treatments
  id                INTEGER PRIMARY KEY AUTOINCREMENT
  appointment_id    INTEGER  -- FK -> appointments.id
  treatment_name    TEXT
  cost              REAL
  duration_minutes  INTEGER

TABLE: invoices
  id            INTEGER PRIMARY KEY AUTOINCREMENT
  patient_id    INTEGER  -- FK -> patients.id
  invoice_date  DATE
  total_amount  REAL
  paid_amount   REAL
  status        TEXT  -- 'Paid', 'Pending', 'Overdue'

IMPORTANT RULES:
- Use SQLite date functions: DATE('now'), DATE('now', '-1 month'), strftime('%Y-%m', col)
- Always use table aliases for JOINs
- For revenue questions, use the invoices table (total_amount column)
- For treatment cost questions, use the treatments table (cost column)
- ONLY return a raw SQL SELECT statement — no explanation, no markdown, no backticks
"""

SEED_MEMORY = [
    {"question": "How many patients do we have?",
     "sql": "SELECT COUNT(*) AS total_patients FROM patients;"},
    {"question": "List all doctors and their specializations",
     "sql": "SELECT name, specialization, department FROM doctors ORDER BY specialization, name;"},
    {"question": "Which doctor has the most appointments?",
     "sql": "SELECT d.name, d.specialization, COUNT(a.id) AS appointment_count FROM doctors d JOIN appointments a ON a.doctor_id = d.id GROUP BY d.id, d.name ORDER BY appointment_count DESC LIMIT 1;"},
    {"question": "What is the total revenue?",
     "sql": "SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices;"},
    {"question": "Show revenue by doctor",
     "sql": "SELECT d.name, d.specialization, ROUND(SUM(i.total_amount), 2) AS total_revenue FROM invoices i JOIN appointments a ON a.patient_id = i.patient_id JOIN doctors d ON d.id = a.doctor_id GROUP BY d.id, d.name ORDER BY total_revenue DESC;"},
    {"question": "Top 5 patients by total spending",
     "sql": "SELECT p.first_name, p.last_name, p.city, ROUND(SUM(i.total_amount), 2) AS total_spending FROM invoices i JOIN patients p ON p.id = i.patient_id GROUP BY p.id, p.first_name, p.last_name ORDER BY total_spending DESC LIMIT 5;"},
    {"question": "Show unpaid invoices",
     "sql": "SELECT i.id, p.first_name, p.last_name, i.total_amount, i.paid_amount, ROUND(i.total_amount - i.paid_amount, 2) AS balance, i.status FROM invoices i JOIN patients p ON p.id = i.patient_id WHERE i.status IN ('Pending', 'Overdue') ORDER BY i.status;"},
    {"question": "Which city has the most patients?",
     "sql": "SELECT city, COUNT(*) AS patient_count FROM patients GROUP BY city ORDER BY patient_count DESC LIMIT 1;"},
    {"question": "How many cancelled appointments last quarter?",
     "sql": "SELECT COUNT(*) AS cancelled_count FROM appointments WHERE status = 'Cancelled' AND appointment_date >= DATE('now', '-3 months');"},
    {"question": "What percentage of appointments are no-shows?",
     "sql": "SELECT ROUND(100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) / COUNT(*), 2) AS no_show_percentage FROM appointments;"},
    {"question": "Show monthly appointment count for the past 6 months",
     "sql": "SELECT strftime('%Y-%m', appointment_date) AS month, COUNT(*) AS appointment_count FROM appointments WHERE appointment_date >= DATE('now', '-6 months') GROUP BY month ORDER BY month;"},
    {"question": "List patients who visited more than 3 times",
     "sql": "SELECT p.first_name, p.last_name, COUNT(a.id) AS visit_count FROM appointments a JOIN patients p ON p.id = a.patient_id GROUP BY p.id, p.first_name, p.last_name HAVING COUNT(a.id) > 3 ORDER BY visit_count DESC;"},
    {"question": "List patients with overdue invoices",
     "sql": "SELECT DISTINCT p.first_name, p.last_name, p.email, ROUND(i.total_amount - i.paid_amount, 2) AS outstanding FROM invoices i JOIN patients p ON p.id = i.patient_id WHERE i.status = 'Overdue' ORDER BY outstanding DESC;"},
    {"question": "Compare revenue between departments",
     "sql": "SELECT d.department, ROUND(SUM(i.total_amount), 2) AS total_revenue FROM invoices i JOIN appointments a ON a.patient_id = i.patient_id JOIN doctors d ON d.id = a.doctor_id GROUP BY d.department ORDER BY total_revenue DESC;"},
    {"question": "Show patient registration trend by month",
     "sql": "SELECT strftime('%Y-%m', registered_date) AS month, COUNT(*) AS new_patients FROM patients GROUP BY month ORDER BY month;"},
]


class NL2SQLEngine:
    """
    Direct NL2SQL engine:
      1. Sends question + schema to Groq → gets raw SQL back
      2. Validates the SQL (SELECT only)
      3. Executes against clinic.db
      4. Returns structured result dict
    """

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GROQ_API_KEY not set. Add it to your .env file.\n"
                "Get a free key at https://console.groq.com"
            )
        self.client   = Groq(api_key=api_key)
        self.db_path  = DB_PATH
        self.memory   = SEED_MEMORY.copy()   # in-memory Q&A cache
        print("✓ NL2SQLEngine ready  (Groq llama-3.3-70b-versatile + SQLite)")

    # ── SQL generation ────────────────────────────────────────────────────

    def _find_similar(self, question: str) -> Optional[str]:
        """Return cached SQL if a very similar question was asked before."""
        q = question.lower().strip()
        for pair in self.memory:
            if pair["question"].lower().strip() == q:
                return pair["sql"]
        return None

    def _generate_sql(self, question: str) -> str:
        """Call Groq to convert natural language → SQL."""
        response = self.client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            temperature=0.1,
            max_tokens=512,
            messages=[
                {"role": "system", "content": DB_SCHEMA},
                {"role": "user",   "content": f"Write a SQL query for: {question}\n\nReturn ONLY the SQL query, nothing else."},
            ],
        )
        raw = response.choices[0].message.content.strip()

        # Strip markdown fences if model adds them
        raw = re.sub(r"^```(?:sql)?\s*", "", raw, flags=re.IGNORECASE)
        raw = re.sub(r"\s*```$", "", raw)
        return raw.strip()

    # ── SQL validation ────────────────────────────────────────────────────

    @staticmethod
    def validate_sql(sql: str) -> tuple[bool, str]:
        s = sql.strip().lstrip(";").strip()
        if not s.upper().startswith("SELECT"):
            return False, "Only SELECT queries are allowed."
        forbidden = re.compile(
            r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|TRUNCATE"
            r"|EXEC|EXECUTE|xp_|sp_|GRANT|REVOKE|SHUTDOWN|ATTACH|DETACH)\b",
            re.IGNORECASE,
        )
        if forbidden.search(s):
            return False, "Query contains forbidden keywords."
        if re.search(r"\bsqlite_master\b|\bsqlite_sequence\b", s, re.IGNORECASE):
            return False, "Access to system tables is not allowed."
        return True, ""

    # ── SQL execution ────────────────────────────────────────────────────

    def _run_sql(self, sql: str) -> tuple[list, list]:
        """Execute SQL → returns (columns, rows)."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.execute(sql)
            rows = cur.fetchall()
            columns = [d[0] for d in cur.description] if cur.description else []
            return columns, [list(r) for r in rows]
        finally:
            conn.close()

    # ── Summary generation ───────────────────────────────────────────────

    def _make_summary(self, question: str, columns: list, rows: list) -> str:
        """Ask Groq to write a human-readable summary of the results."""
        if not rows:
            return "No data found for your query."

        preview = rows[:5]
        data_str = json.dumps({"columns": columns, "rows": preview}, default=str)

        response = self.client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            temperature=0.3,
            max_tokens=200,
            messages=[
                {"role": "system", "content":
                    "You are a helpful clinic data assistant. "
                    "Write a short 1-2 sentence summary of the SQL query results. "
                    "Be specific with numbers. No markdown."},
                {"role": "user", "content":
                    f"Question: {question}\nResults: {data_str}\nSummarize:"},
            ],
        )
        return response.choices[0].message.content.strip()

    # ── Main entry point ─────────────────────────────────────────────────

    async def ask(self, question: str) -> dict:
        """
        Full pipeline: question → SQL → execute → summary → dict result.
        Returns a dict compatible with ChatResponse in main.py.
        """
        # 1. Check memory cache first
        cached_sql = self._find_similar(question)

        # 2. Generate SQL (from cache or LLM)
        sql = cached_sql or self._generate_sql(question)

        # 3. Validate
        valid, reason = self.validate_sql(sql)
        if not valid:
            return {
                "message":   f"Query rejected: {reason}",
                "sql_query": sql,
                "error":     reason,
                "columns":   None, "rows": None, "row_count": None,
                "chart":     None, "chart_type": None,
            }

        # 4. Execute
        try:
            columns, rows = self._run_sql(sql)
        except Exception as e:
            return {
                "message":   f"Database error: {str(e)}",
                "sql_query": sql,
                "error":     str(e),
                "columns":   None, "rows": None, "row_count": None,
                "chart":     None, "chart_type": None,
            }

        # 5. Handle no results
        if not rows:
            return {
                "message":   "No data found for your query.",
                "sql_query": sql,
                "columns":   columns, "rows": [], "row_count": 0,
                "chart":     None, "chart_type": None,
                "error":     None,
            }

        # 6. Generate summary
        summary = self._make_summary(question, columns, rows)

        # 7. Save to memory for future reuse
        self.memory.append({"question": question, "sql": sql})

        # 8. Generate simple chart data for numeric results
        chart = self._make_chart(question, columns, rows)

        return {
            "message":   summary,
            "sql_query": sql,
            "columns":   columns,
            "rows":      rows,
            "row_count": len(rows),
            "chart":     chart,
            "chart_type": "bar" if chart else None,
            "error":     None,
        }

    # ── Chart generation ─────────────────────────────────────────────────

    def _make_chart(self, question: str, columns: list, rows: list) -> Optional[dict]:
        """Generate a simple Plotly-compatible chart dict for numeric data."""
        if not rows or len(columns) < 2:
            return None
        try:
            import plotly.graph_objects as go

            # Find first text col and first numeric col
            label_col = columns[0]
            value_col = None
            for col in columns[1:]:
                try:
                    float(rows[0][columns.index(col)])
                    value_col = col
                    break
                except (TypeError, ValueError):
                    continue

            if not value_col:
                return None

            x_idx = columns.index(label_col)
            y_idx = columns.index(value_col)
            x_vals = [str(r[x_idx]) for r in rows[:20]]
            y_vals = [r[y_idx] for r in rows[:20]]

            fig = go.Figure(go.Bar(x=x_vals, y=y_vals, name=value_col))
            fig.update_layout(
                title=question[:60],
                xaxis_title=label_col,
                yaxis_title=value_col,
                height=400,
            )
            return json.loads(fig.to_json())
        except Exception:
            return None

    def memory_count(self) -> int:
        return len(self.memory)


# ─── Singleton holder (used by main.py) ─────────────────────────────────────

_engine: Optional[NL2SQLEngine] = None

def get_engine() -> NL2SQLEngine:
    global _engine
    if _engine is None:
        _engine = NL2SQLEngine()
    return _engine


# ─── Smoke test ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    async def test():
        print("=== Smoke Test ===")
        engine = NL2SQLEngine()
        questions = [
            "How many patients do we have?",
            "Which doctor has the most appointments?",
            "What is the total revenue?",
        ]
        for q in questions:
            print(f"\nQ: {q}")
            result = await engine.ask(q)
            print(f"  SQL     : {result['sql_query']}")
            print(f"  Rows    : {result['row_count']}")
            print(f"  Summary : {result['message']}")
            if result.get("error"):
                print(f"  ERROR   : {result['error']}")
        print("\n✓ Smoke test complete")

    asyncio.run(test())
