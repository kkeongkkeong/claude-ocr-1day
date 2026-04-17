from typing import Optional
from datetime import datetime

from fastapi import APIRouter

from services.storage_service import load_expenses

router = APIRouter()


@router.get("/summary")
def get_summary(month: Optional[str] = None):
    """
    month: YYYY-MM 형식 (미입력 시 전체)
    """
    expenses = load_expenses()

    now = datetime.now()
    this_month = now.strftime("%Y-%m")

    if month:
        target = expenses
        filtered = [e for e in target if e.get("receipt_date", "").startswith(month)]
    else:
        filtered = expenses

    total_amount = sum(e.get("total_amount", 0) for e in filtered)

    this_month_amount = sum(
        e.get("total_amount", 0)
        for e in expenses
        if e.get("receipt_date", "").startswith(this_month)
    )

    category_map: dict[str, int] = {}
    for e in filtered:
        cat = e.get("category") or "기타"
        category_map[cat] = category_map.get(cat, 0) + e.get("total_amount", 0)

    category_summary = [
        {"category": cat, "amount": amount}
        for cat, amount in sorted(category_map.items(), key=lambda x: -x[1])
    ]

    return {
        "total_amount": total_amount,
        "this_month_amount": this_month_amount,
        "category_summary": category_summary,
        "period": month or "전체",
        "count": len(filtered),
    }
