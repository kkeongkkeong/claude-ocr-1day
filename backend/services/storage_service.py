import json
import uuid
import os
from datetime import datetime, timezone
from pathlib import Path

DATA_FILE = Path(os.environ.get(
    "DATA_FILE_PATH",
    Path(__file__).parent.parent / "data" / "expenses.json"
))


def load_expenses() -> list:
    if not DATA_FILE.exists():
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_expenses(data: list) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def append_expense(item: dict) -> dict:
    item["id"] = str(uuid.uuid4())
    item["created_at"] = datetime.now(timezone.utc).isoformat()
    expenses = load_expenses()
    expenses.append(item)
    save_expenses(expenses)
    return item


def get_expense_by_id(expense_id: str) -> dict | None:
    return next((e for e in load_expenses() if e.get("id") == expense_id), None)


def update_expense(expense_id: str, updates: dict) -> dict | None:
    expenses = load_expenses()
    for i, expense in enumerate(expenses):
        if expense.get("id") == expense_id:
            expenses[i] = {**expense, **updates, "id": expense_id}
            save_expenses(expenses)
            return expenses[i]
    return None


def delete_expense(expense_id: str) -> bool:
    expenses = load_expenses()
    filtered = [e for e in expenses if e.get("id") != expense_id]
    if len(filtered) == len(expenses):
        return False
    save_expenses(filtered)
    return True
