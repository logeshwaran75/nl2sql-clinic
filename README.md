# NL2SQL Clinic API 🏥

> Ask questions about clinic data in **plain English** — no SQL required!

**Built for:** Cogninest AI — AI/ML Developer Intern Assignment  
**LLM:** Groq `llama-3.3-70b-versatile` (free tier)  
**Backend:** FastAPI + SQLite  
**NL2SQL Engine:** Direct Groq prompting with full schema context  

---

## 🎯 What This Does

```
You type:   "Show me the top 5 patients by total spending"
                          ↓
System generates:   SELECT p.first_name, p.last_name,
                    SUM(i.total_amount) AS total_spending ...
                          ↓
Returns:    Real data + human summary + Plotly chart
```

---

## 🏗️ Architecture

```
User Question (plain English)
          │
          ▼
  FastAPI  →  POST /chat
          │
          ▼
  NL2SQLEngine (vanna_setup.py)
  ┌─────────────────────────────────────────┐
  │  1. Check memory cache (15 seed pairs)  │
  │  2. Send question + DB schema to Groq   │
  │  3. Groq returns raw SQL                │
  │  4. Validate SQL (SELECT only)          │
  │  5. Execute against clinic.db (SQLite)  │
  │  6. Groq generates human summary        │
  │  7. Plotly chart for numeric results    │
  └─────────────────────────────────────────┘
          │
          ▼
  JSON Response
  { message, sql_query, columns, rows,
    row_count, chart, latency_ms }
```

---

## 🗄️ Database Schema

The system uses a **clinic management SQLite database** with 5 tables:

| Table | Records | Description |
|---|---|---|
| `patients` | 200 | Patient details, city, gender, DOB |
| `doctors` | 15 | Doctors across 5 specializations |
| `appointments` | 500 | 12 months of appointment history |
| `treatments` | ~286 | Treatments linked to appointments |
| `invoices` | 300 | Billing records (Paid/Pending/Overdue) |

**5 Specializations:** Dermatology · Cardiology · Orthopedics · General · Pediatrics  
**10 Cities:** Mumbai · Delhi · Bangalore · Chennai · Hyderabad · Pune · Kolkata · Ahmedabad · Jaipur · Surat

---

## ⚙️ Tech Stack

| Technology | Version | Purpose |
|---|---|---|
| Python | 3.10+ | Backend language |
| FastAPI | Latest | REST API framework |
| Groq SDK | Latest | LLM for SQL generation |
| SQLite | Built-in | Database |
| Plotly | Latest | Chart generation |
| python-dotenv | Latest | Environment variable management |

**LLM Provider:** Groq (Option B from assignment) — `llama-3.3-70b-versatile`

---

## 🚀 Setup Instructions

### Prerequisites
- Python 3.10 or higher
- Free Groq API key from 👉 https://console.groq.com

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/nl2sql-clinic.git
cd nl2sql-clinic
```

### 2. Create virtual environment
```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Set up environment variables
```bash
# Copy the example file
copy .env.example .env       # Windows
cp .env.example .env         # Mac/Linux

# Open .env and add your Groq API key
GROQ_API_KEY=your_groq_key_here
```

> ⚠️ Never share or commit your `.env` file — it is gitignored.

### 5. Create the database
```bash
python setup_database.py
```

Output:
```
✓ Schema created
  ✓ Inserted 15 doctors
  ✓ Inserted 200 patients
  ✓ Inserted 500 appointments
  ✓ Inserted 286 treatments
  ✓ Inserted 300 invoices
```

### 6. Seed agent memory
```bash
python seed_memory.py
```

Pre-loads 15 verified Q→SQL pairs so the system has a head-start.

### 7. Start the API server
```bash
uvicorn main:app --port 8000 --reload
```

Open 👉 **http://localhost:8000/docs** for interactive Swagger UI

---

## ⚡ One-Command Setup

```bash
pip install -r requirements.txt && python setup_database.py && python seed_memory.py && uvicorn main:app --port 8000
```

---

## 📡 API Endpoints

### POST `/chat` — Ask a question

**Request:**
```json
{
  "question": "Show me the top 5 patients by total spending"
}
```

**Response:**
```json
{
  "message": "The top 5 patients by total spending are John Smith with ₹7,850...",
  "sql_query": "SELECT p.first_name, p.last_name, ROUND(SUM(i.total_amount),2) AS total_spending FROM invoices i JOIN patients p ON p.id = i.patient_id GROUP BY p.id ORDER BY total_spending DESC LIMIT 5;",
  "columns": ["first_name", "last_name", "total_spending"],
  "rows": [["John", "Smith", 7850.50], ["Jane", "Doe", 6200.00]],
  "row_count": 5,
  "chart": { "data": [...], "layout": {...} },
  "chart_type": "bar",
  "error": null,
  "latency_ms": 6468
}
```

---

### GET `/health` — Health check

**Response:**
```json
{
  "status": "ok",
  "database": "connected",
  "agent_memory_items": 15
}
```

---

## 🔒 Security Features

| Feature | Details |
|---|---|
| SQL Validation | Only SELECT allowed — blocks DROP, DELETE, INSERT, UPDATE, etc. |
| System table block | sqlite_master and system tables blocked |
| Rate limiting | 20 requests per minute per IP |
| Query caching | 5-minute TTL cache for repeated questions |
| No hardcoded keys | All secrets via `.env` file |

---

## 🧪 Testing

Run the automated test script to test all 20 assignment questions:

```bash
# Make sure server is running first, then in a new terminal:
python test_and_generate_results.py
```

This automatically:
- Sends all 20 questions to the API
- Captures real SQL, rows, and latency
- Writes `RESULTS.md` with actual pass/fail results

---

## 💡 Example Questions

```
"How many patients do we have?"
"Which doctor has the most appointments?"
"What is the total revenue?"
"Show revenue by doctor"
"Top 5 patients by spending"
"Show unpaid invoices"
"Which city has the most patients?"
"What percentage of appointments are no-shows?"
"Show monthly appointment count for the past 6 months"
"List patients with overdue invoices"
```

---

## 📁 Project Structure

```
nl2sql-clinic/
├── main.py                       # FastAPI app — /chat and /health endpoints
├── vanna_setup.py                # NL2SQL engine — Groq + SQLite pipeline
├── setup_database.py             # Creates clinic.db with schema + dummy data
├── seed_memory.py                # Pre-seeds 15 Q&A pairs into memory
├── test_and_generate_results.py  # Auto-tests 20 questions, writes RESULTS.md
├── requirements.txt              # All Python dependencies
├── .env.example                  # Environment variable template
├── .env                          # Your secrets — gitignored ❌ never commit
├── README.md                     # This file
├── RESULTS.md                    # Auto-generated test results (20 questions)
└── clinic.db                     # SQLite database (auto-generated)
```

---

## 🎁 Bonus Features Implemented

- ✅ **Chart generation** — Plotly bar charts for numeric/grouped results
- ✅ **Input validation** — Min 3 / max 500 characters enforced
- ✅ **Query caching** — Repeated questions served instantly (5 min TTL)
- ✅ **Rate limiting** — 20 requests/minute per IP address
- ✅ **Structured logging** — All requests logged with SQL and latency
- ✅ **Memory seeding** — 15 verified Q→SQL pairs pre-loaded on startup

---

## 🔑 Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | ✅ Yes | Your Groq API key from https://console.groq.com |
| `DB_PATH` | ❌ Optional | Path to SQLite DB (default: `clinic.db`) |

---

## 📬 Submission

**Assignment:** AI/ML Developer Intern — Cogninest AI  
**LLM Choice:** Option B — Groq (`llama-3.3-70b-versatile`)  
**Submitted by:** Logeshwaran N  

---

*Built with ❤️ using Groq · FastAPI · SQLite*
