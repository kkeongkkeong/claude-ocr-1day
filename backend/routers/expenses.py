from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.storage_service import (
    append_expense,
    delete_expense,
    get_expense_by_id,
    load_expenses,
    update_expense,
)

router = APIRouter()


class ExpenseUpdate(BaseModel):
    store_name: Optional[str] = None
    receipt_date: Optional[str] = None
    receipt_time: Optional[str] = None
    category: Optional[str] = None
    items: Optional[list] = None
    subtotal: Optional[int] = None
    discount: Optional[int] = None
    tax: Optional[int] = None
    total_amount: Optional[int] = None
    payment_method: Optional[str] = None


@router.get("/expenses")
def get_expenses(from_date: Optional[str] = None, to_date: Optional[str] = None):
    expenses = load_expenses()

    if from_date:
        expenses = [e for e in expenses if e.get("receipt_date", "") >= from_date]
    if to_date:
        expenses = [e for e in expenses if e.get("receipt_date", "") <= to_date]

    return expenses


@router.post("/expenses", status_code=201)
def create_expense(expense: dict):
    return append_expense(expense)


@router.get("/expenses/{expense_id}")
def get_expense(expense_id: str):
    expense = get_expense_by_id(expense_id)
    if not expense:
        raise HTTPException(status_code=404, detail="해당 지출 항목을 찾을 수 없습니다.")
    return expense


@router.put("/expenses/{expense_id}")
def update_expense_endpoint(expense_id: str, updates: ExpenseUpdate):
    updated = update_expense(expense_id, updates.model_dump(exclude_none=True))
    if not updated:
        raise HTTPException(status_code=404, detail="해당 지출 항목을 찾을 수 없습니다.")
    return updated


@router.delete("/expenses/{expense_id}")
def delete_expense_endpoint(expense_id: str):
    if not delete_expense(expense_id):
        raise HTTPException(status_code=404, detail="해당 지출 항목을 찾을 수 없습니다.")
    return {"message": "삭제되었습니다.", "id": expense_id}
