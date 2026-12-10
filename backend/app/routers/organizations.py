"""Organization membership, clinic review, and pharmacy access endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..audit import audit
from ..db import get_db
from ..models import Organization, OrganizationMembership, OrganizationReviewMessage, User
from ..security import get_current_user, require_role
from ..services import iso

router = APIRouter(prefix="/api", tags=["organizations"])
REVIEW_NOTICE = (
    "This status records internal administrative review only; it is not external "
    "legal or entity verification and grants no patient-data access."
)
PHARMACY_NOTICE = (
    "Pharmacy access is available to this organization's members; it grants no "
    "access to patient data outside prescriptions addressed to this pharmacy."
)


class OrganizationRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    kind: Literal["clinic", "pharmacy"]


class OrganizationReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject", "request_information", "suspend"]
    information_request: str | None = Field(default=None, max_length=1000)

    @field_validator("information_request")
    @classmethod
    def trim_information_request(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_information_request(self) -> "OrganizationReviewIn":
        if self.decision == "request_information" and not self.information_request:
            raise ValueError("information_request_required")
        if self.decision != "request_information" and self.information_request is not None:
            raise ValueError("information_request_only_for_request_information")
        return self


class OrganizationInformationResponseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def trim_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("response_required")
        return value


def _review_message_out(message: OrganizationReviewMessage) -> dict:
    return {
        "id": message.id,
        "author_role": message.author_role,
        "content": message.content,
        "created_at": iso(message.created_at),
    }

def _organization_out(organization: Organization, membership_id: str | None = None) -> dict:
    is_pharmacy = organization.kind == "pharmacy"
    review_state = organization.review_state
    if is_pharmacy and review_state in ("pending_review", "needs_information"):
        review_state = "admin_approved"
    if is_pharmacy and review_state == "admin_approved":
        review_state = "active"
    return {
        "id": organization.id,
        "name": organization.name,
        "kind": organization.kind,
        "review_state": review_state,
        "created_by_user_id": organization.created_by_user_id,
        "created_at": iso(organization.created_at),
        "updated_at": iso(organization.updated_at),
        "reviewer_user_id": organization.reviewer_user_id,
        "reviewed_at": iso(organization.reviewed_at),
        "review_basis": "not_required" if is_pharmacy else "administrative_only",
        "notice": PHARMACY_NOTICE if is_pharmacy else REVIEW_NOTICE,
        **({"membership_id": membership_id} if membership_id is not None else {}),
    }


@router.post(
    "/organizations/request",
    summary="Request an organization",
    description=(
        "Creates a clinic or pharmacy request and records the requester as a member. "
        "Membership and internal review grant no patient-data permissions."
    ),
)
def request_organization(
    body: OrganizationRequestIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "organization_name_required")

    organization = Organization(
        name=name,
        kind=body.kind,
        review_state="admin_approved" if body.kind == "pharmacy" else "pending_review",
        created_by_user_id=user.id,
        reviewed_at=datetime.now(timezone.utc) if body.kind == "pharmacy" else None,
    )
    db.add(organization)
    db.flush()
    membership = OrganizationMembership(
        organization_id=organization.id,
        user_id=user.id,
    )
    db.add(membership)
    db.flush()
    audit(
        db,
        "organization.request",
        user,
        "organization",
        organization.id,
        kind=organization.kind,
        status=organization.review_state,
    )
    return _organization_out(organization, membership.id)


@router.get(
    "/me/organizations",
    summary="List my organizations",
    description="Lists organizations for which the authenticated user is recorded as a member.",
)
def list_my_organizations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Organization, OrganizationMembership.id)
        .join(
            OrganizationMembership,
            OrganizationMembership.organization_id == Organization.id,
        )
        .where(OrganizationMembership.user_id == user.id)
        .order_by(Organization.created_at.desc())
    ).all()
    audit(
        db,
        "organization.list",
        user,
        "organization",
        count=len(rows),
    )
    return [_organization_out(organization, membership_id) for organization, membership_id in rows]


@router.get(
    "/admin/organizations",
    summary="List organizations for review",
    description="Admin-only metadata listing; names are user-submitted and not independently verified.",
)
def list_organizations(
    limit: int = Query(default=100, ge=1, le=500),
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    organizations = db.scalars(
        select(Organization).order_by(Organization.created_at.desc()).limit(limit)
    ).all()
    audit(
        db,
        "organization.admin_list",
        user,
        "organization",
        count=len(organizations),
    )
    return [_organization_out(organization) for organization in organizations]


@router.get(
    "/organizations/{organization_id}/review-messages",
    summary="List organization review messages",
    description="Visible only to the organization requester and administrators.",
)
def list_organization_review_messages(
    organization_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    organization = db.get(Organization, organization_id)
    if organization is None or (
        user.role != "admin" and organization.created_by_user_id != user.id
    ):
        raise HTTPException(404, "not_found")

    messages = db.scalars(
        select(OrganizationReviewMessage)
        .where(OrganizationReviewMessage.organization_id == organization.id)
        .order_by(OrganizationReviewMessage.created_at, OrganizationReviewMessage.id)
        .limit(100)
    ).all()
    audit(
        db,
        "organization.review_messages_list",
        user,
        "organization",
        organization.id,
        count=len(messages),
    )
    return [_review_message_out(message) for message in messages]


@router.post(
    "/organizations/{organization_id}/information-response",
    summary="Respond to an organization information request",
    description=(
        "Only the organization requester can respond while internal review is waiting "
        "for information. The response returns the request to pending internal review."
    ),
)
def respond_to_organization_information_request(
    organization_id: str,
    body: OrganizationInformationResponseIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    organization = db.get(Organization, organization_id)
    if organization is None or organization.created_by_user_id != user.id:
        raise HTTPException(404, "not_found")
    if organization.review_state != "needs_information":
        raise HTTPException(409, "organization_not_waiting_for_information")

    db.add(
        OrganizationReviewMessage(
            organization_id=organization.id,
            author_user_id=user.id,
            author_role="owner",
            content=body.content,
        )
    )
    organization.review_state = "pending_review"
    audit(
        db,
        "organization.information_response",
        user,
        "organization",
        organization.id,
        status=organization.review_state,
        decision="information_response",
    )
    return _organization_out(organization)


@router.post(
    "/admin/organizations/{organization_id}/review",
    summary="Review an organization request",
    description=(
        "Performs internal administrative review only; approval is not external legal/entity "
        "verification and does not grant patient-data access."
    ),
)
def review_organization(
    organization_id: str,
    body: OrganizationReviewIn,
    user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(404, "not_found")

    transitions = {
        "pending_review": {
            "approve": "admin_approved",
            "reject": "admin_rejected",
            "request_information": "needs_information",
        },
        "needs_information": {
            "approve": "admin_approved",
            "reject": "admin_rejected",
        },
        "admin_approved": {"suspend": "suspended"},
    }
    next_state = transitions.get(organization.review_state, {}).get(body.decision)
    if next_state is None:
        raise HTTPException(409, "invalid_organization_transition")
    if body.decision == "request_information" and not body.information_request:
        raise HTTPException(422, "information_request_required")

    organization.review_state = next_state
    organization.reviewer_user_id = user.id
    organization.reviewed_at = datetime.now(timezone.utc)
    if body.decision == "request_information":
        db.add(
            OrganizationReviewMessage(
                organization_id=organization.id,
                author_user_id=user.id,
                author_role="admin",
                content=body.information_request,
            )
        )
    audit(
        db,
        "organization.review",
        user,
        "organization",
        organization.id,
        kind=organization.kind,
        status=organization.review_state,
        decision=body.decision,
    )
    return _organization_out(organization)
