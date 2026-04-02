"""
seed_memory.py
Pre-seeds the Vanna 2.0 DemoAgentMemory with 15 verified question-SQL pairs
so the agent has a strong head-start on clinic queries.

Run AFTER setup_database.py:
    python seed_memory.py
"""

import asyncio
import uuid
from datetime import datetime

from vanna.capabilities.agent_memory.base import AgentMemory
from vanna.core.tool import ToolContext
from vanna.core.user import User
from vanna.integrations.local.agent_memory import DemoAgentMemory
from vanna.integrations.sqlite import SqliteRunner

# 15 verified Q&A pairs covering all required categories
SEED_PAIRS = [
    # ── Patient queries ──────────────────────────────────────────────────────
    {
        "question": "How many patients do we have?",
        "sql": "SELECT COUNT(*) AS total_patients FROM patients;",
    },
    {
        "question": "List all patients",
        "sql": (
            "SELECT id, first_name, last_name, email, city, gender "
            "FROM patients ORDER BY last_name, first_name;"
        ),
    },
    {
        "question": "How many female patients do we have?",
        "sql": "SELECT COUNT(*) AS female_patients FROM patients WHERE gender = 'F';",
    },
    {
        "question": "Which city has the most patients?",
        "sql": (
            "SELECT city, COUNT(*) AS patient_count "
            "FROM patients "
            "GROUP BY city "
            "ORDER BY patient_count DESC "
            "LIMIT 1;"
        ),
    },
    {
        "question": "Show patients registered in the last 3 months",
        "sql": (
            "SELECT first_name, last_name, city, registered_date "
            "FROM patients "
            "WHERE registered_date >= DATE('now', '-3 months') "
            "ORDER BY registered_date DESC;"
        ),
    },
    # ── Doctor queries ───────────────────────────────────────────────────────
    {
        "question": "List all doctors and their specializations",
        "sql": (
            "SELECT name, specialization, department "
            "FROM doctors "
            "ORDER BY specialization, name;"
        ),
    },
    {
        "question": "Which doctor has the most appointments?",
        "sql": (
            "SELECT d.name, d.specialization, COUNT(a.id) AS appointment_count "
            "FROM doctors d "
            "JOIN appointments a ON a.doctor_id = d.id "
            "GROUP BY d.id, d.name, d.specialization "
            "ORDER BY appointment_count DESC "
            "LIMIT 1;"
        ),
    },
    # ── Appointment queries ──────────────────────────────────────────────────
    {
        "question": "Show me appointments for last month",
        "sql": (
            "SELECT a.id, p.first_name, p.last_name, d.name AS doctor, "
            "       a.appointment_date, a.status "
            "FROM appointments a "
            "JOIN patients p ON p.id = a.patient_id "
            "JOIN doctors  d ON d.id = a.doctor_id "
            "WHERE strftime('%Y-%m', a.appointment_date) = "
            "      strftime('%Y-%m', DATE('now', '-1 month')) "
            "ORDER BY a.appointment_date;"
        ),
    },
    {
        "question": "How many cancelled appointments are there in the last quarter?",
        "sql": (
            "SELECT COUNT(*) AS cancelled_count "
            "FROM appointments "
            "WHERE status = 'Cancelled' "
            "AND appointment_date >= DATE('now', '-3 months');"
        ),
    },
    {
        "question": "What percentage of appointments are no-shows?",
        "sql": (
            "SELECT "
            "  ROUND(100.0 * SUM(CASE WHEN status = 'No-Show' THEN 1 ELSE 0 END) "
            "        / COUNT(*), 2) AS no_show_percentage "
            "FROM appointments;"
        ),
    },
    # ── Financial queries ────────────────────────────────────────────────────
    {
        "question": "What is the total revenue?",
        "sql": "SELECT ROUND(SUM(total_amount), 2) AS total_revenue FROM invoices;",
    },
    {
        "question": "Show revenue by doctor",
        "sql": (
            "SELECT d.name, d.specialization, "
            "       ROUND(SUM(i.total_amount), 2) AS total_revenue "
            "FROM invoices i "
            "JOIN appointments a ON a.patient_id = i.patient_id "
            "JOIN doctors d      ON d.id = a.doctor_id "
            "GROUP BY d.id, d.name, d.specialization "
            "ORDER BY total_revenue DESC;"
        ),
    },
    {
        "question": "Show unpaid invoices",
        "sql": (
            "SELECT i.id, p.first_name, p.last_name, "
            "       i.total_amount, i.paid_amount, "
            "       ROUND(i.total_amount - i.paid_amount, 2) AS balance, "
            "       i.status, i.invoice_date "
            "FROM invoices i "
            "JOIN patients p ON p.id = i.patient_id "
            "WHERE i.status IN ('Pending', 'Overdue') "
            "ORDER BY i.status, i.invoice_date;"
        ),
    },
    # ── Time-based queries ───────────────────────────────────────────────────
    {
        "question": "Show monthly appointment count for the past 6 months",
        "sql": (
            "SELECT strftime('%Y-%m', appointment_date) AS month, "
            "       COUNT(*) AS appointment_count "
            "FROM appointments "
            "WHERE appointment_date >= DATE('now', '-6 months') "
            "GROUP BY month "
            "ORDER BY month;"
        ),
    },
    {
        "question": "Top 5 patients by total spending",
        "sql": (
            "SELECT p.first_name, p.last_name, p.city, "
            "       ROUND(SUM(i.total_amount), 2) AS total_spending "
            "FROM invoices i "
            "JOIN patients p ON p.id = i.patient_id "
            "GROUP BY p.id, p.first_name, p.last_name, p.city "
            "ORDER BY total_spending DESC "
            "LIMIT 5;"
        ),
    },
]


async def seed(memory: DemoAgentMemory) -> None:
    """Inject all seed pairs directly into the memory store."""

    # Shared dummy context (no real conversation needed for seeding)
    seed_user = User(
        id="seed-script",
        username="seed_script",
        group_memberships=["user"],
    )
    ctx = ToolContext(
        user=seed_user,
        conversation_id="seed-" + str(uuid.uuid4()),
        request_id=str(uuid.uuid4()),
        agent_memory=memory,
    )

    for pair in SEED_PAIRS:
        await memory.save_tool_usage(
            question=pair["question"],
            tool_name="run_sql",
            args={"sql": pair["sql"]},
            context=ctx,
            success=True,
            metadata={"source": "seed_memory.py", "verified": True},
        )

    print(f"✓ Seeded {len(SEED_PAIRS)} question-SQL pairs into agent memory")


async def main():
    """
    Build a standalone memory instance, seed it, then verify by searching.
    In the real app, vanna_setup.create_agent() returns the same memory object.
    """
    print("Seeding agent memory...")
    memory = DemoAgentMemory(max_items=10_000)
    await seed(memory)

    # Quick verification search
    seed_user = User(id="verify", username="verify", group_memberships=["user"])
    ctx = ToolContext(
        user=seed_user,
        conversation_id="verify-session",
        request_id=str(uuid.uuid4()),
        agent_memory=memory,
    )

    results = await memory.search_similar_usage(
        question="How many patients are there?",
        context=ctx,
        limit=3,
        similarity_threshold=0.3,
    )

    print(f"\n✓ Verification search — top {len(results)} similar memories found:")
    for r in results:
        print(f"  [{r.similarity_score:.2f}] {r.memory.question}")
        print(f"         SQL: {r.memory.args.get('sql', '')[:80]}...")

    print("\n✓ seed_memory.py completed successfully")
    print("  Note: Memory is in-RAM only. The main app re-seeds on each startup.")
    print("  To persist: replace DemoAgentMemory with a database-backed store.\n")


if __name__ == "__main__":
    asyncio.run(main())
