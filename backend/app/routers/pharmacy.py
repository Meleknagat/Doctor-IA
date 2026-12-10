"""Organization-scoped pharmacy stock and prescription fulfillment."""
from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import (
    Organization,
    OrganizationMembership,
    PharmacyInventoryItem,
    PharmacyStockMovement,
    User,
)
from ..security import require_role
from ..services import iso

router = APIRouter(prefix="/api/pharmacy", tags=["pharmacy"])
MAX_QUANTITY = 1_000_000_000


class InventoryItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=160)
    strength: str | None = Field(default=None, max_length=80)
    quantity_on_hand: int = Field(ge=0, le=MAX_QUANTITY)
    reorder_threshold: int = Field(default=0, ge=0, le=MAX_QUANTITY)
    expires_on: date | None = None

    @field_validator("name", "strength")
    @classmethod
    def trim_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("must_not_be_blank")
        return value


class StockAdjustment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: str = Field(min_length=1, max_length=32)
    quantity_change: int = Field(ge=-MAX_QUANTITY, le=MAX_QUANTITY)
    reason: Literal["delivery", "correction"]

    @model_validator(mode="after")
    def delivery_must_add_stock(self) -> "StockAdjustment":
        if self.quantity_change == 0:
            raise ValueError("quantity_change_must_not_be_zero")
        if self.reason == "delivery" and self.quantity_change <= 0:
            raise ValueError("delivery_must_increase_stock")
        return self


def _approved_pharmacy(
    db: Session,
    user: User,
    organization_id: str,
) -> Organization:
    organization = db.scalar(
        select(Organization)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(
            Organization.id == organization_id,
            OrganizationMembership.user_id == user.id,
            Organization.kind == "pharmacy",
        )
        .with_for_update()
    )
    if organization is None:
        raise HTTPException(404, "pharmacy_organization_not_found")
    if organization.review_state in ("admin_rejected", "suspended"):
        raise HTTPException(403, "pharmacy_organization_unavailable")
    return organization


def _item_out(item: PharmacyInventoryItem) -> dict:
    return {
        "id": item.id,
        "organization_id": item.organization_id,
        "name": item.name,
        "strength": item.strength,
        "quantity_on_hand": item.quantity_on_hand,
        "reorder_threshold": item.reorder_threshold,
        "expires_on": item.expires_on.isoformat() if item.expires_on else None,
        "created_at": iso(item.created_at),
        "updated_at": iso(item.updated_at),
    }


def _movement_out(movement: PharmacyStockMovement) -> dict:
    return {
        "id": movement.id,
        "item_id": movement.item_id,
        "prescription_id": movement.prescription_id,
        "quantity_change": movement.quantity_change,
        "resulting_quantity": movement.resulting_quantity,
        "reason": movement.reason,
        "created_at": iso(movement.created_at),
    }


@router.get("/inventory")
def list_inventory(
    organization_id: str = Query(min_length=1, max_length=32),
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    _approved_pharmacy(db, user, organization_id)
    items = db.scalars(
        select(PharmacyInventoryItem)
        .where(PharmacyInventoryItem.organization_id == organization_id)
        .order_by(PharmacyInventoryItem.name, PharmacyInventoryItem.strength)
    ).all()
    return [_item_out(item) for item in items]


@router.post("/inventory", status_code=201)
def create_inventory_item(
    body: InventoryItemCreate,
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    organization = _approved_pharmacy(db, user, body.organization_id)
    item = PharmacyInventoryItem(
        organization_id=organization.id,
        name=body.name,
        strength=body.strength,
        quantity_on_hand=body.quantity_on_hand,
        reorder_threshold=body.reorder_threshold,
        expires_on=body.expires_on,
        created_by_user_id=user.id,
    )
    db.add(item)
    db.flush()
    if body.quantity_on_hand > 0:
        db.add(
            PharmacyStockMovement(
                item_id=item.id,
                organization_id=organization.id,
                quantity_change=body.quantity_on_hand,
                resulting_quantity=body.quantity_on_hand,
                reason="opening_balance",
                actor_user_id=user.id,
            )
        )
    audit(
        db,
        "pharmacy.inventory.create",
        user,
        "pharmacy_inventory_item",
        item.id,
        reason="opening_balance",
        count=body.quantity_on_hand,
    )
    return _item_out(item)


@router.post("/inventory/{item_id}/adjust")
def adjust_inventory(
    item_id: str,
    body: StockAdjustment,
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    organization = _approved_pharmacy(db, user, body.organization_id)
    item = db.scalar(
        select(PharmacyInventoryItem)
        .where(
            PharmacyInventoryItem.id == item_id,
            PharmacyInventoryItem.organization_id == organization.id,
        )
        .with_for_update()
    )
    if item is None:
        raise HTTPException(404, "inventory_item_not_found")
    resulting_quantity = item.quantity_on_hand + body.quantity_change
    if resulting_quantity < 0:
        raise HTTPException(409, "inventory_quantity_below_zero")
    if resulting_quantity > MAX_QUANTITY:
        raise HTTPException(409, "inventory_quantity_limit_exceeded")
    item.quantity_on_hand = resulting_quantity
    movement = PharmacyStockMovement(
        item_id=item.id,
        organization_id=organization.id,
        quantity_change=body.quantity_change,
        resulting_quantity=resulting_quantity,
        reason=body.reason,
        actor_user_id=user.id,
    )
    db.add(movement)
    db.flush()
    audit(
        db,
        "pharmacy.inventory.adjust",
        user,
        "pharmacy_stock_movement",
        movement.id,
        reason=body.reason,
        count=resulting_quantity,
    )
    return {"item": _item_out(item), "movement": _movement_out(movement)}


@router.get("/inventory/{item_id}/movements")
def list_inventory_movements(
    item_id: str,
    organization_id: str = Query(min_length=1, max_length=32),
    limit: int = Query(default=50, ge=1, le=200),
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    organization = _approved_pharmacy(db, user, organization_id)
    item_exists = db.scalar(
        select(PharmacyInventoryItem.id).where(
            PharmacyInventoryItem.id == item_id,
            PharmacyInventoryItem.organization_id == organization.id,
        )
    )
    if item_exists is None:
        raise HTTPException(404, "inventory_item_not_found")
    movements = db.scalars(
        select(PharmacyStockMovement)
        .where(
            PharmacyStockMovement.item_id == item_id,
            PharmacyStockMovement.organization_id == organization.id,
        )
        .order_by(PharmacyStockMovement.created_at.desc(), PharmacyStockMovement.id.desc())
        .limit(limit)
    ).all()
    return [_movement_out(movement) for movement in movements]
