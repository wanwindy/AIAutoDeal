"""
Account, position, and order endpoints.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, status

from aiautodeal.services import (
    AccountCreate,
    AccountOut,
    OrderOut,
    PositionOut,
    create_account,
    get_account,
    list_accounts,
    list_orders,
    list_positions,
)

router = APIRouter()


@router.get("/", response_model=list[AccountOut])
def api_list_accounts() -> list[AccountOut]:
    return list(list_accounts())


@router.post("/", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def api_create_account(payload: AccountCreate) -> AccountOut:
    return create_account(payload)


@router.get("/{account_id}", response_model=AccountOut)
def api_get_account(account_id: uuid.UUID) -> AccountOut:
    account = get_account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.get("/{account_id}/positions", response_model=list[PositionOut])
def api_list_positions(account_id: uuid.UUID) -> list[PositionOut]:
    account = get_account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return list_positions(account_id)


@router.get("/{account_id}/orders", response_model=list[OrderOut])
def api_list_orders(account_id: uuid.UUID) -> list[OrderOut]:
    account = get_account(account_id)
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return list_orders(account_id)
