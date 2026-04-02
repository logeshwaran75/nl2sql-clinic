"""
test_and_generate_results.py

Automatically tests all 20 assignment questions against the running API
and generates a real RESULTS.md file with actual SQL, results, and pass/fail.

USAGE:
  1. Make sure server is running:  uvicorn main:app --port 8000 --reload
  2. Run this script:              python test_and_generate_results.py
  3. Check RESULTS.md — it will be auto-generated with real results!
"""

import requests
import json
import time
from datetime import datetime

# ─── Config ──────────────────────────────────────────────────────────────────

API_URL    = "http://127.0.0.1:8000/chat"
HEALTH_URL = "http://127.0.0.1:8000/health"
OUTPUT     = "RESULTS.md"
TIMEOUT    = 60  # seconds per request

# ─── 20 Test Questions (from assignment) ─────────────────────────────────────

QUESTIONS = [
    {"id": 1,  "question": "How many patients do we have?",
               "expected": "Returns count"},
    {"id": 2,  "question": "List all doctors and their specializations",
               "expected": "Returns doctor list"},
    {"id": 3,  "question": "Show me appointments for last month",
               "expected": "Filters by date"},
    {"id": 4,  "question": "Which doctor has the most appointments?",
               "expected": "Aggregation + ordering"},
    {"id": 5,  "question": "What is the total revenue?",
               "expected": "SUM of invoice amounts"},
    {"id": 6,  "question": "Show revenue by doctor",
               "expected": "JOIN + GROUP BY"},
    {"id": 7,  "question": "How many cancelled appointments last quarter?",
               "expected": "Status filter + date"},
    {"id": 8,  "question": "Top 5 patients by spending",
               "expected": "JOIN + ORDER + LIMIT"},
    {"id": 9,  "question": "Average treatment cost by specialization",
               "expected": "Multi-table JOIN + AVG"},
    {"id": 10, "question": "Show monthly appointment count for the past 6 months",
               "expected": "Date grouping"},
    {"id": 11, "question": "Which city has the most patients?",
               "expected": "GROUP BY + COUNT"},
    {"id": 12, "question": "List patients who visited more than 3 times",
               "expected": "HAVING clause"},
    {"id": 13, "question": "Show unpaid invoices",
               "expected": "Status filter"},
    {"id": 14, "question": "What percentage of appointments are no-shows?",
               "expected": "Percentage calculation"},
    {"id": 15, "question": "Show the busiest day of the week for appointments",
               "expected": "Date function"},
    {"id": 16, "question": "Revenue trend by month",
               "expected": "Time series"},
    {"id": 17, "question": "Average appointment duration by doctor",
               "expected": "AVG + GROUP BY"},
    {"id": 18, "question": "List patients with overdue invoices",
               "expected": "JOIN + filter"},
    {"id": 19, "question": "Compare revenue between departments",
               "expected": "JOIN + GROUP BY"},
    {"id": 20, "question": "Show patient registration trend by month",
               "expected": "Date grouping"},
]

# ─── Helpers ─────────────────────────────────────────────────────────────────

def check_server():
    """Make sure the server is running before testing."""
    try:
        r = requests.get(HEALTH_URL, timeout=5)
        data = r.json()
        print(f"✓ Server is running — DB: {data['database']} | Memory items: {data['agent_memory_items']}")
        return True
    except Exception:
        print("✗ ERROR: Server is not running!")
        print("  Please start it first:  uvicorn main:app --port 8000 --reload")
        return False


def ask_question(question: str) -> dict:
    """Send a question to the API and return the full response."""
    try:
        resp = requests.post(
            API_URL,
            json={"question": question},
            timeout=TIMEOUT,
        )
        return resp.json()
    except requests.exceptions.Timeout:
        return {"error": "Request timed out after 60 seconds", "message": "Timeout"}
    except Exception as e:
        return {"error": str(e), "message": "Connection error"}


def is_pass(result: dict) -> bool:
    """Determine if a test passed — has SQL + rows returned with no error."""
    if result.get("error"):
        return False
    if not result.get("sql_query"):
        return False
    # row_count can be 0 for valid queries with no matching data
    if result.get("row_count") is None and result.get("rows") is None:
        return False
    return True


def format_rows_preview(columns, rows, max_rows=3) -> str:
    """Format a small preview of result rows as a markdown table."""
    if not columns or not rows:
        return "_No rows returned_"

    lines = []
    # Header
    lines.append("| " + " | ".join(str(c) for c in columns) + " |")
    lines.append("| " + " | ".join(["---"] * len(columns)) + " |")
    # Rows (max 3 preview)
    for row in rows[:max_rows]:
        lines.append("| " + " | ".join(str(v) for v in row) + " |")
    if len(rows) > max_rows:
        lines.append(f"_... and {len(rows) - max_rows} more rows_")
    return "\n".join(lines)


# ─── Main Test Runner ─────────────────────────────────────────────────────────

def run_tests() -> list:
    """Run all 20 tests and return results list."""
    results = []
    passed  = 0
    failed  = 0

    print("\n" + "="*55)
    print("   NL2SQL — Running 20 Assignment Test Questions")
    print("="*55)

    for item in QUESTIONS:
        qid      = item["id"]
        question = item["question"]
        expected = item["expected"]

        print(f"\n[{qid:02d}/20] {question}")
        print(f"       Expected: {expected}")

        result    = ask_question(question)
        passed_q  = is_pass(result)

        if passed_q:
            passed += 1
            status = "✅ PASS"
        else:
            failed += 1
            status = "❌ FAIL"

        latency = result.get("latency_ms", "N/A")
        rows    = result.get("row_count", 0) or 0
        sql     = result.get("sql_query", "")

        print(f"       Status  : {status}")
        print(f"       Rows    : {rows} | Latency: {latency}ms")
        if sql:
            print(f"       SQL     : {sql[:80]}{'...' if len(sql)>80 else ''}")
        if result.get("error"):
            print(f"       Error   : {result['error'][:100]}")

        results.append({
            "id":       qid,
            "question": question,
            "expected": expected,
            "status":   status,
            "passed":   passed_q,
            "sql":      sql,
            "columns":  result.get("columns"),
            "rows":     result.get("rows"),
            "row_count":rows,
            "message":  result.get("message", ""),
            "error":    result.get("error"),
            "latency":  latency,
            "chart":    result.get("chart") is not None,
        })

        # Small delay to avoid rate limiting
        time.sleep(1)

    print("\n" + "="*55)
    print(f"   FINAL SCORE: {passed}/20 passed | {failed}/20 failed")
    print("="*55 + "\n")

    return results, passed, failed


# ─── RESULTS.md Generator ─────────────────────────────────────────────────────

def write_results_md(results: list, passed: int, failed: int):
    """Write the real RESULTS.md with all test outcomes."""

    now        = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total      = len(results)
    avg_lat    = sum(r["latency"] for r in results if isinstance(r["latency"], int))
    avg_lat    = round(avg_lat / total) if total else 0
    pass_rate  = round((passed / total) * 100)

    lines = []

    # ── Header ────────────────────────────────────────────────────────────
    lines += [
        "# RESULTS.md — NL2SQL Test Results",
        "",
        f"**System:** NL2SQL Clinic · Groq llama-3.3-70b-versatile · SQLite",
        f"**Tested on:** {now}",
        f"**Score:** {passed} / {total} ({pass_rate}%)",
        f"**Average latency:** ~{avg_lat} ms",
        "",
        "---",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|---|---|",
        f"| Total questions | {total} |",
        f"| ✅ Passed | {passed} |",
        f"| ❌ Failed | {failed} |",
        f"| Pass rate | {pass_rate}% |",
        f"| Avg latency | {avg_lat} ms |",
        "",
        "---",
        "",
        "## Detailed Results",
        "",
    ]

    # ── Per-question results ──────────────────────────────────────────────
    for r in results:
        lines += [
            f"### Q{r['id']} — {r['question']}",
            "",
            f"**Expected behavior:** {r['expected']}",
            f"**Status:** {r['status']}",
            f"**Latency:** {r['latency']} ms",
            f"**Rows returned:** {r['row_count']}",
            f"**Chart generated:** {'Yes ✅' if r['chart'] else 'No'}",
            "",
        ]

        # SQL
        if r["sql"]:
            lines += [
                "**Generated SQL:**",
                "```sql",
                r["sql"],
                "```",
                "",
            ]
        else:
            lines += ["**Generated SQL:** _None generated_", ""]

        # Result summary / message
        if r["message"]:
            lines += [f"**Result summary:** {r['message']}", ""]

        # Result preview table
        if r["columns"] and r["rows"]:
            lines += [
                "**Result preview:**",
                "",
                format_rows_preview(r["columns"], r["rows"]),
                "",
            ]
        elif r["row_count"] == 0:
            lines += ["**Result:** No data found for this query.", ""]

        # Error
        if r["error"]:
            lines += [f"**Error:** `{r['error']}`", ""]

        lines += ["---", ""]

    # ── Footer notes ──────────────────────────────────────────────────────
    lines += [
        "## Notes",
        "",
        "- All SQL generated by Groq `llama-3.3-70b-versatile` model",
        "- SQL validation enforced: SELECT only, no dangerous keywords",
        "- Results executed against `clinic.db` (SQLite)",
        "- Memory seeded with 15 verified Q&A pairs on startup",
        "- Rate limiting: 20 requests/minute per IP",
        "- Query caching: 5-minute TTL for repeated questions",
        "",
    ]

    # Write file
    content = "\n".join(lines)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"✓ RESULTS.md written successfully → {OUTPUT}")
    print(f"  {total} questions | {passed} passed | {failed} failed")


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🚀 NL2SQL Auto Test Script")
    print("   This will test all 20 assignment questions")
    print("   and generate RESULTS.md automatically.\n")

    # Check server is up
    if not check_server():
        exit(1)

    print("\n⏳ Starting tests... (each question takes ~5-15 seconds)\n")

    # Run all 20 tests
    results, passed, failed = run_tests()

    # Write RESULTS.md
    write_results_md(results, passed, failed)

    print("\n✅ All done!")
    print("   → Open RESULTS.md to see your full test report")
    print("   → Add it to GitHub before submitting\n")
