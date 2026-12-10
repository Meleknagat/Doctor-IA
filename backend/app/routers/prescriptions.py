"""Patient-authorized prescription routing, pharmacy fulfillment, and secure order messages."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import (
    CareRelationship,
    Medication,
    Organization,
    OrganizationMembership,
    PharmacyInventoryItem,
    PharmacyStockMovement,
    Prescription,
    Profile,
    Report,
    SecureConversation,
    SecureMessage,
    ShareGrant,
    User,
)
from ..security import (
    clinician_is_approved,
    get_current_user,
    require_approved_clinician,
    require_role,
)
from ..services import add_timeline, iso, notify

router = APIRouter(prefix="/api", tags=["prescriptions"])
PRESCRIPTION_CONSENT_VERSION = "2026.12-prescription-v1"
MAX_ITEMS = 20


class PrescriptionItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    strength: str | None = Field(default=None, max_length=80)
    form: str = Field(min_length=1, max_length=80)
    dosage: str = Field(min_length=1, max_length=120)
    route: str = Field(min_length=1, max_length=80)
    frequency: str = Field(min_length=1, max_length=120)
    duration: str = Field(min_length=1, max_length=120)
    quantity: int = Field(ge=1, le=1_000_000)
    instructions: str | None = Field(default=None, max_length=500)

    @field_validator("name", "strength", "form", "dosage", "route", "frequency", "duration", "instructions")
    @classmethod
    def trim_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("must_not_be_blank")
        return value


class PrescriptionCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profile_id: str = Field(min_length=1, max_length=32)
    organization_id: str = Field(min_length=1, max_length=32)
    report_id: str | None = Field(default=None, max_length=32)
    items: list[PrescriptionItemIn] = Field(min_length=1, max_length=MAX_ITEMS)
    instructions: str | None = Field(default=None, max_length=1000)

    @field_validator("instructions")
    @classmethod
    def trim_instructions(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class PharmacyResponseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=1000)

    @field_validator("reason")
    @classmethod
    def trim_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("reason_required")
        return value


class ClarificationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def trim_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("message_required")
        return value


class OrderMessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def trim_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("message_required")
        return value


def _pharmacy_organization(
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
            Organization.kind == "pharmacy",
            OrganizationMembership.user_id == user.id,
        )
    )
    if not organization:
        raise HTTPException(404, "pharmacy_organization_not_found")
    if organization.review_state in ("admin_rejected", "suspended"):
        raise HTTPException(403, "pharmacy_organization_unavailable")
    return organization


def _prescription_out(db: Session, prescription: Prescription) -> dict:
    profile = db.get(Profile, prescription.profile_id)
    organization = db.get(Organization, prescription.organization_id)
    clinician = db.get(User, prescription.clinician_user_id)
    patient = db.get(User, profile.owner_user_id) if profile else None
    return {
        "id": prescription.id,
        "profile_id": prescription.profile_id,
        "patient_name": profile.display_name if profile else None,
        "report_id": prescription.report_id,
        "relationship_id": prescription.relationship_id,
        "clinician_user_id": prescription.clinician_user_id,
        "clinician_name": clinician.display_name if clinician else None,
        "organization_id": prescription.organization_id,
        "pharmacy_name": organization.name if organization else None,
        "patient_user_id": patient.id if patient else None,
        "items": prescription.items or [],
        "instructions": prescription.instructions,
        "status": prescription.status,
        "pharmacy_response": prescription.pharmacy_response,
        "dispensed_items": prescription.dispensed_items or [],
        "patient_authorized_at": iso(prescription.patient_authorized_at),
        "dispensed_at": iso(prescription.dispensed_at),
        "created_at": iso(prescription.created_at),
        "updated_at": iso(prescription.updated_at),
    }


def _active_relationship(
    db: Session,
    profile_id: str,
    clinician_id: str,
) -> CareRelationship | None:
    return db.scalar(
        select(CareRelationship).where(
            CareRelationship.profile_id == profile_id,
            CareRelationship.clinician_user_id == clinician_id,
            CareRelationship.status == "accepted",
            CareRelationship.revoked_at.is_(None),
            CareRelationship.scope == "profile_summary",
        )
    )


def _order_for_user(
    db: Session,
    user: User,
    prescription_id: str,
) -> Prescription:
    prescription = db.get(Prescription, prescription_id)
    profile = db.get(Profile, prescription.profile_id) if prescription else None
    allowed = False
    if prescription and profile:
        if user.role == "patient":
            allowed = profile.owner_user_id == user.id
        elif user.role == "clinician":
            allowed = (
                prescription.clinician_user_id == user.id
                and clinician_is_approved(db, user.id)
            )
        elif user.role == "pharmacy":
            if (
                prescription.organization_id
                and prescription.status not in ("awaiting_patient_authorization", "cancelled")
            ):
                _pharmacy_organization(db, user, prescription.organization_id)
                allowed = True
    if not prescription or not allowed:
        raise HTTPException(404, "not_found")
    return prescription


def _order_conversation(db: Session, prescription: Prescription) -> SecureConversation:
    conversation = db.scalar(
        select(SecureConversation).where(
            SecureConversation.prescription_id == prescription.id
        )
    )
    if not conversation:
        raise HTTPException(409, "prescription_messaging_unavailable")
    return conversation


def _pharmacy_members(db: Session, organization_id: str) -> list[User]:
    return db.scalars(
        select(User)
        .join(OrganizationMembership, OrganizationMembership.user_id == User.id)
        .where(
            OrganizationMembership.organization_id == organization_id,
            User.role == "pharmacy",
            User.disabled.is_(False),
        )
    ).all()


def _notify_prescription_participants(
    db: Session,
    prescription: Prescription,
    *,
    sender_id: str | None,
    kind: str,
    title: str,
) -> None:
    profile = db.get(Profile, prescription.profile_id)
    recipients = {
        user.id: user
        for user in (
            [db.get(User, profile.owner_user_id)] if profile else []
        ) + (
            [db.get(User, prescription.clinician_user_id)]
            if prescription.clinician_user_id
            else []
        )
        + (
            _pharmacy_members(db, prescription.organization_id)
            if prescription.organization_id
            else []
        )
        if user and not user.disabled and user.id != sender_id
    }
    for recipient in recipients.values():
        link = {
            "patient": "/dashboard",
            "clinician": "/doctor-portal",
            "pharmacy": "/pharmacy-portal",
        }.get(recipient.role, "/notifications")
        notify(
            db,
            recipient.id,
            kind,
            title,
            link=link,
        )


@router.get("/pharmacies")
def list_pharmacies(
    _user: User = Depends(require_approved_clinician()),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(Organization)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .join(User, User.id == OrganizationMembership.user_id)
        .where(
            Organization.kind == "pharmacy",
            Organization.review_state.notin_(("admin_rejected", "suspended")),
            User.role == "pharmacy",
            User.disabled.is_(False),
        )
        .distinct()
        .order_by(Organization.name)
    ).all()
    return [{"id": organization.id, "name": organization.name} for organization in rows]


@router.post("/prescriptions", status_code=201)
def create_prescription(
    body: PrescriptionCreateIn,
    user: User = Depends(require_approved_clinician()),
    db: Session = Depends(get_db),
):
    profile = db.get(Profile, body.profile_id)
    relationship = (
        _active_relationship(db, profile.id, user.id)
        if profile and profile.relationship_to_owner == "self"
        else None
    )
    if not profile or not relationship:
        raise HTTPException(404, "authorized_patient_not_found")
    organization = db.scalar(
        select(Organization)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .join(User, User.id == OrganizationMembership.user_id)
        .where(
            Organization.id == body.organization_id,
            Organization.kind == "pharmacy",
            Organization.review_state.notin_(("admin_rejected", "suspended")),
            User.role == "pharmacy",
            User.disabled.is_(False),
        )
    )
    if not organization:
        raise HTTPException(404, "pharmacy_not_found")
    if body.report_id:
        shared_report = db.scalar(
            select(ShareGrant.id)
            .join(Report, ShareGrant.report_id == Report.id)
            .where(
                Report.id == body.report_id,
                Report.profile_id == profile.id,
                ShareGrant.grantee_user_id == user.id,
                ShareGrant.revoked_at.is_(None),
            )
        )
        if not shared_report:
            raise HTTPException(404, "shared_report_not_found")

    items = [
        {"id": uuid.uuid4().hex, **item.model_dump()}
        for item in body.items
    ]
    prescription = Prescription(
        profile_id=profile.id,
        report_id=body.report_id,
        relationship_id=relationship.id,
        clinician_user_id=user.id,
        organization_id=organization.id,
        items=items,
        instructions=body.instructions,
        status="awaiting_patient_authorization",
    )
    db.add(prescription)
    db.flush()
    notify(
        db,
        profile.owner_user_id,
        "prescription_authorization",
        "A prescription is waiting for your authorization",
        link="/dashboard",
    )
    audit(db, "prescription.create", user, "prescription", prescription.id, status=prescription.status, count=len(items))
    return _prescription_out(db, prescription)


@router.get("/prescriptions")
def list_patient_prescriptions(
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(Prescription)
        .join(Profile, Prescription.profile_id == Profile.id)
        .where(Profile.owner_user_id == user.id)
        .order_by(Prescription.created_at.desc())
    ).all()
    audit(db, "prescription.patient_list", user, "prescription", count=len(rows))
    return [_prescription_out(db, prescription) for prescription in rows]


@router.get("/clinician/prescriptions")
def list_clinician_prescriptions(
    user: User = Depends(require_approved_clinician()),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(Prescription)
        .where(Prescription.clinician_user_id == user.id)
        .order_by(Prescription.created_at.desc())
    ).all()
    audit(db, "prescription.clinician_list", user, "prescription", count=len(rows))
    return [_prescription_out(db, prescription) for prescription in rows]


@router.get("/pharmacy/prescriptions")
def list_pharmacy_prescriptions(
    organization_id: str = Query(min_length=1, max_length=32),
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    _pharmacy_organization(db, user, organization_id)
    rows = db.scalars(
        select(Prescription)
        .where(
            Prescription.organization_id == organization_id,
            Prescription.status != "awaiting_patient_authorization",
            Prescription.status != "cancelled",
        )
        .order_by(Prescription.created_at.desc())
    ).all()
    audit(db, "prescription.pharmacy_list", user, "organization", organization_id, count=len(rows))
    return [_prescription_out(db, prescription) for prescription in rows]


@router.get("/prescriptions/{prescription_id}")
def get_prescription(
    prescription_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    audit(db, "prescription.read", user, "prescription", prescription.id)
    return _prescription_out(db, prescription)


@router.post("/prescriptions/{prescription_id}/authorize")
def authorize_prescription(
    prescription_id: str,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status != "awaiting_patient_authorization":
        raise HTTPException(409, "prescription_not_awaiting_authorization")
    if not prescription.relationship_id or not prescription.clinician_user_id:
        raise HTTPException(409, "prescription_relationship_unavailable")
    relationship = _active_relationship(
        db, prescription.profile_id, prescription.clinician_user_id
    )
    if not relationship or relationship.id != prescription.relationship_id:
        raise HTTPException(409, "care_relationship_inactive")
    organization = db.get(Organization, prescription.organization_id)
    if not organization or organization.review_state in ("admin_rejected", "suspended"):
        raise HTTPException(409, "pharmacy_unavailable")
    now = datetime.now(timezone.utc)
    prescription.status = "sent"
    prescription.patient_authorized_at = now
    db.add(
        SecureConversation(
            relationship_id=relationship.id,
            prescription_id=prescription.id,
            profile_id=prescription.profile_id,
            patient_user_id=user.id,
            clinician_user_id=prescription.clinician_user_id,
            consent_version=PRESCRIPTION_CONSENT_VERSION,
            patient_consented_at=now,
        )
    )
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_sent",
        title="A patient authorized a prescription for this pharmacy",
    )
    audit(db, "prescription.authorize", user, "prescription", prescription.id, status=prescription.status, granted=True)
    return _prescription_out(db, prescription)


@router.post("/prescriptions/{prescription_id}/cancel")
def cancel_prescription(
    prescription_id: str,
    user: User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status not in ("awaiting_patient_authorization", "sent"):
        raise HTTPException(409, "prescription_cannot_be_cancelled")
    prescription.status = "cancelled"
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_cancelled",
        title="A patient cancelled a prescription",
    )
    audit(db, "prescription.cancel", user, "prescription", prescription.id, status=prescription.status)
    return _prescription_out(db, prescription)


@router.post("/prescriptions/{prescription_id}/clarification")
def respond_to_pharmacy_clarification(
    prescription_id: str,
    body: ClarificationIn,
    user: User = Depends(require_approved_clinician()),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status != "clarification_requested":
        raise HTTPException(409, "clarification_not_requested")
    conversation = _order_conversation(db, prescription)
    message = SecureMessage(
        conversation_id=conversation.id,
        sender_user_id=user.id,
        content=body.content,
    )
    db.add(message)
    conversation.updated_at = datetime.now(timezone.utc)
    prescription.status = "clarification_answered"
    prescription.pharmacy_response = body.content
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_clarification",
        title="A clinician replied to a prescription clarification",
    )
    audit(db, "prescription.clarification_reply", user, "prescription", prescription.id, status=prescription.status)
    return _prescription_out(db, prescription)


@router.get("/prescriptions/{prescription_id}/messages")
def list_prescription_messages(
    prescription_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    conversation = _order_conversation(db, prescription)
    now = datetime.now(timezone.utc)
    unread = db.scalars(
        select(SecureMessage).where(
            SecureMessage.conversation_id == conversation.id,
            SecureMessage.sender_user_id != user.id,
            SecureMessage.read_at.is_(None),
        )
    ).all()
    for message in unread:
        message.read_at = now
    messages = db.scalars(
        select(SecureMessage)
        .where(SecureMessage.conversation_id == conversation.id)
        .order_by(SecureMessage.created_at, SecureMessage.id)
    ).all()
    audit(db, "secure_message.prescription_read", user, "prescription", prescription.id, count=len(unread), scope="secure_messaging")
    return [
        {
            "id": message.id,
            "sender_user_id": message.sender_user_id,
            "content": message.content,
            "created_at": iso(message.created_at),
            "read_at": iso(message.read_at),
        }
        for message in messages
    ]


@router.post("/prescriptions/{prescription_id}/messages", status_code=201)
def send_prescription_message(
    prescription_id: str,
    body: OrderMessageIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status == "cancelled":
        raise HTTPException(409, "prescription_cancelled")
    conversation = _order_conversation(db, prescription)
    message = SecureMessage(
        conversation_id=conversation.id,
        sender_user_id=user.id,
        content=body.content,
    )
    db.add(message)
    conversation.updated_at = datetime.now(timezone.utc)
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_message",
        title="New secure prescription message",
    )
    audit(db, "secure_message.prescription_send", user, "prescription", prescription.id, scope="secure_messaging")
    return {
        "id": message.id,
        "sender_user_id": message.sender_user_id,
        "content": message.content,
        "created_at": iso(message.created_at),
        "read_at": None,
    }


@router.post("/pharmacy/prescriptions/{prescription_id}/accept")
def accept_prescription(
    prescription_id: str,
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status not in ("sent", "clarification_answered"):
        raise HTTPException(409, "prescription_not_ready_for_acceptance")
    prescription.status = "accepted"
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_accepted",
        title="A pharmacy accepted the prescription",
    )
    audit(db, "prescription.accept", user, "prescription", prescription.id, status=prescription.status)
    return _prescription_out(db, prescription)


@router.post("/pharmacy/prescriptions/{prescription_id}/clarification")
def request_prescription_clarification(
    prescription_id: str,
    body: ClarificationIn,
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status not in ("sent", "accepted"):
        raise HTTPException(409, "prescription_not_eligible_for_clarification")
    conversation = _order_conversation(db, prescription)
    db.add(
        SecureMessage(
            conversation_id=conversation.id,
            sender_user_id=user.id,
            content=body.content,
        )
    )
    conversation.updated_at = datetime.now(timezone.utc)
    prescription.status = "clarification_requested"
    prescription.pharmacy_response = body.content
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_clarification",
        title="A pharmacy requested prescription clarification",
    )
    audit(db, "prescription.clarification_request", user, "prescription", prescription.id, status=prescription.status)
    return _prescription_out(db, prescription)


@router.post("/pharmacy/prescriptions/{prescription_id}/reject")
def reject_prescription(
    prescription_id: str,
    body: PharmacyResponseIn,
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status not in ("sent", "clarification_answered"):
        raise HTTPException(409, "prescription_not_eligible_for_rejection")
    prescription.status = "rejected"
    prescription.pharmacy_response = body.reason
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_rejected",
        title="A pharmacy could not fulfill the prescription",
    )
    audit(db, "prescription.reject", user, "prescription", prescription.id, status=prescription.status, reason="correction")
    return _prescription_out(db, prescription)


@router.post("/pharmacy/prescriptions/{prescription_id}/dispense")
def dispense_prescription(
    prescription_id: str,
    user: User = Depends(require_role("pharmacy")),
    db: Session = Depends(get_db),
):
    prescription = _order_for_user(db, user, prescription_id)
    if prescription.status != "accepted":
        raise HTTPException(409, "prescription_not_accepted")
    if prescription.dispensed_at is not None or prescription.dispensed_items:
        raise HTTPException(409, "prescription_already_dispensed")

    grouped: dict[tuple[str, str], dict] = {}
    for line in prescription.items or []:
        key = (line["name"].casefold(), (line.get("strength") or "").casefold())
        group = grouped.setdefault(key, {"required": 0, "lines": []})
        group["required"] += line["quantity"]
        group["lines"].append(line)

    allocations: dict[str, int] = defaultdict(int)
    stock_items: dict[str, PharmacyInventoryItem] = {}
    today = date.today()
    for (name, strength), group in grouped.items():
        candidates = db.scalars(
            select(PharmacyInventoryItem)
            .where(PharmacyInventoryItem.organization_id == prescription.organization_id)
            .order_by(PharmacyInventoryItem.expires_on, PharmacyInventoryItem.created_at)
            .with_for_update()
        ).all()
        candidates = [
            item
            for item in candidates
            if item.name.casefold() == name
            and (item.strength or "").casefold() == strength
            and item.quantity_on_hand > 0
        ]
        usable = [
            item
            for item in candidates
            if item.expires_on is None or item.expires_on >= today
        ]
        if sum(item.quantity_on_hand for item in usable) < group["required"]:
            raise HTTPException(
                409,
                {
                    "code": "insufficient_stock",
                    "medication": group["lines"][0]["name"],
                },
            )
        remaining = group["required"]
        for item in usable:
            amount = min(remaining, item.quantity_on_hand)
            if amount:
                allocations[item.id] += amount
                stock_items[item.id] = item
                remaining -= amount
            if remaining == 0:
                break

    for item_id, quantity in allocations.items():
        item = stock_items[item_id]
        item.quantity_on_hand -= quantity
        db.add(
            PharmacyStockMovement(
                item_id=item.id,
                organization_id=item.organization_id,
                quantity_change=-quantity,
                resulting_quantity=item.quantity_on_hand,
                reason="dispensing",
                actor_user_id=user.id,
                prescription_id=prescription.id,
            )
        )

    patient_profile = db.get(Profile, prescription.profile_id)
    clinician = db.get(User, prescription.clinician_user_id)
    dispensed_items = []
    for line in prescription.items or []:
        instructions = "; ".join(
            part
            for part in (
                line["dosage"],
                line["route"],
                line["frequency"],
                line["duration"],
                line.get("instructions"),
            )
            if part
        )
        db.add(
            Medication(
                profile_id=prescription.profile_id,
                name=line["name"],
                strength=line.get("strength"),
                instructions=instructions[:300],
                prescriber=clinician.display_name if clinician else None,
                source_prescription_id=prescription.id,
                active=True,
                reminder_times=[],
                started_on=today.isoformat(),
            )
        )
        dispensed_items.append(
            {
                "prescription_item_id": line["id"],
                "name": line["name"],
                "strength": line.get("strength"),
                "form": line["form"],
                "dosage": line["dosage"],
                "route": line["route"],
                "frequency": line["frequency"],
                "duration": line["duration"],
                "quantity": line["quantity"],
            }
        )

    prescription.status = "dispensed"
    prescription.dispensed_at = datetime.now(timezone.utc)
    prescription.dispensed_items = dispensed_items
    if patient_profile:
        add_timeline(
            db,
            patient_profile.id,
            "medication",
            "Prescription dispensed",
            ref_type="prescription",
            ref_id=prescription.id,
        )
    _notify_prescription_participants(
        db,
        prescription,
        sender_id=user.id,
        kind="prescription_dispensed",
        title="A pharmacy recorded the prescription as dispensed",
    )
    audit(db, "prescription.dispense", user, "prescription", prescription.id, status=prescription.status, count=len(dispensed_items))
    return _prescription_out(db, prescription)
