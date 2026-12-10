from __future__ import annotations

import base64
import json
import re
from datetime import date, datetime, timezone
from uuid import NAMESPACE_URL, uuid4, uuid5
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Appointment, Document, LabResult, Medication, Prescription, Profile, Report
from .services import iso


_LOCAL_ANALYTE_SYSTEM = "urn:medverse:analyte"
_PRESCRIPTION_STATUS = {
    "awaiting_patient_authorization": "draft",
    "sent": "active",
    "accepted": "active",
    "clarification_requested": "active",
    "clarification_answered": "active",
    "dispensed": "completed",
    "rejected": "cancelled",
    "cancelled": "cancelled",
}
_APPOINTMENT_STATUS = {"planned": "proposed", "done": "fulfilled", "cancelled": "cancelled"}


def _stable_id(resource_type: str, source_id: str) -> str:
    return uuid5(NAMESPACE_URL, f"medverse:{resource_type}:{source_id}").hex


def _append_entry(bundle: dict[str, Any], resource: dict[str, Any]) -> str:
    resource_key = f"medverse:{resource['resourceType']}:{resource['id']}"
    full_url = f"urn:uuid:{uuid5(NAMESPACE_URL, resource_key)}"
    bundle["entry"].append({"fullUrl": full_url, "resource": resource})
    return full_url


def _valid_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return None


def _system_coding(system: str, code: str) -> dict[str, str]:
    return {"coding": [{"system": system, "code": code}]}


def _build_resource_entries(db: Session, profiles: list[Profile], bundle: dict[str, Any]) -> None:
    profile_ids = [profile.id for profile in profiles]
    if not profile_ids:
        return

    patient_refs: dict[str, str] = {}
    for profile in profiles:
        patient = {
            "resourceType": "Patient",
            "id": profile.id,
            "identifier": [{"system": "urn:medverse:profile-id", "value": profile.id}],
            "name": [{"text": profile.display_name}],
            "gender": {
                "female": "female",
                "male": "male",
                "other": "other",
                "unspecified": "unknown",
            }.get(profile.sex, "unknown"),
        }
        if profile.birth_year is not None:
            patient["birthDate"] = str(profile.birth_year)
        patient_refs[profile.id] = _append_entry(bundle, patient)

        for index, allergy in enumerate(profile.allergies or []):
            resource = {
                "resourceType": "AllergyIntolerance",
                "id": _stable_id("allergy", f"{profile.id}:{index}"),
                "verificationStatus": _system_coding(
                    "http://terminology.hl7.org/CodeSystem/allergyintolerance-verification",
                    "unconfirmed",
                ),
                "code": {"text": str(allergy)},
                "patient": {"reference": patient_refs[profile.id]},
            }
            _append_entry(bundle, resource)

        for index, condition in enumerate(profile.conditions or []):
            resource = {
                "resourceType": "Condition",
                "id": _stable_id("condition", f"{profile.id}:{index}"),
                "verificationStatus": _system_coding(
                    "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                    "unconfirmed",
                ),
                "code": {"text": str(condition)},
                "subject": {"reference": patient_refs[profile.id]},
            }
            _append_entry(bundle, resource)

    patient_ref = patient_refs

    for result in db.scalars(
        select(LabResult).where(LabResult.profile_id.in_(profile_ids)).order_by(LabResult.created_at)
    ):
        observation: dict[str, Any] = {
            "resourceType": "Observation",
            "id": result.id,
            "status": "preliminary",
            "category": [{
                "coding": [{
                    "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                    "code": "laboratory",
                    "display": "Laboratory",
                }]
            }],
            "code": {
                "coding": [{
                    "system": _LOCAL_ANALYTE_SYSTEM,
                    "code": result.analyte_code,
                    "display": result.analyte_label,
                }],
                "text": result.analyte_label,
            },
            "subject": {"reference": patient_ref[result.profile_id]},
            "valueQuantity": {"value": result.value},
        }
        if result.unit:
            observation["valueQuantity"]["unit"] = result.unit
        if result.collected_on and _valid_date(result.collected_on):
            observation["effectiveDateTime"] = _valid_date(result.collected_on)
        if result.ref_low is not None or result.ref_high is not None:
            reference_range: dict[str, Any] = {}
            if result.ref_low is not None:
                reference_range["low"] = {"value": result.ref_low}
                if result.unit:
                    reference_range["low"]["unit"] = result.unit
            if result.ref_high is not None:
                reference_range["high"] = {"value": result.ref_high}
                if result.unit:
                    reference_range["high"]["unit"] = result.unit
            observation["referenceRange"] = [reference_range]
        _append_entry(bundle, observation)

    for medication in db.scalars(
        select(Medication).where(Medication.profile_id.in_(profile_ids)).order_by(Medication.created_at)
    ):
        statement: dict[str, Any] = {
            "resourceType": "MedicationStatement",
            "id": medication.id,
            "status": "active" if medication.active else "stopped",
            "medicationCodeableConcept": {
                "text": " ".join(part for part in (medication.name, medication.strength) if part)
            },
            "subject": {"reference": patient_ref[medication.profile_id]},
            "dateAsserted": iso(medication.created_at),
        }
        period: dict[str, str] = {}
        start = _valid_date(medication.started_on)
        end = _valid_date(medication.stopped_on)
        if start:
            period["start"] = start
        if end:
            period["end"] = end
        if period:
            statement["effectivePeriod"] = period
        if medication.instructions:
            statement["dosage"] = [{"text": medication.instructions}]
        _append_entry(bundle, statement)

    for prescription in db.scalars(
        select(Prescription).where(Prescription.profile_id.in_(profile_ids)).order_by(Prescription.created_at)
    ):
        if not isinstance(prescription.items, list):
            raise ValueError("invalid_prescription_items")
        for index, item in enumerate(prescription.items):
            if not isinstance(item, dict):
                raise ValueError("invalid_prescription_item")
            name = item.get("name")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("invalid_prescription_item_name")
            medication_text = " ".join(
                part for part in (name, item.get("strength")) if isinstance(part, str) and part.strip()
            )
            dosage_parts = [
                item.get("dosage"),
                f"Route: {item['route']}" if item.get("route") else None,
                f"Frequency: {item['frequency']}" if item.get("frequency") else None,
                f"Duration: {item['duration']}" if item.get("duration") else None,
                item.get("instructions"),
            ]
            dosage_text = "; ".join(part.strip() for part in dosage_parts if isinstance(part, str) and part.strip())
            request: dict[str, Any] = {
                "resourceType": "MedicationRequest",
                "id": _stable_id("medication-request", f"{prescription.id}:{index}"),
                "identifier": [{
                    "system": "urn:medverse:prescription-item",
                    "value": f"{prescription.id}:{index}",
                }],
                "status": _PRESCRIPTION_STATUS.get(prescription.status, "unknown"),
                "intent": "order",
                "medicationCodeableConcept": {"text": medication_text},
                "subject": {"reference": patient_ref[prescription.profile_id]},
                "statusReason": {"text": f"MEDVERSE workflow status: {prescription.status}"},
            }
            if prescription.created_at:
                request["authoredOn"] = iso(prescription.created_at)
            if dosage_text:
                request["dosageInstruction"] = [{"text": dosage_text}]
            quantity = item.get("quantity")
            if isinstance(quantity, int) and quantity > 0:
                dispense_quantity: dict[str, Any] = {"value": quantity}
                if isinstance(item.get("form"), str) and item["form"].strip():
                    dispense_quantity["unit"] = item["form"]
                request["dispenseRequest"] = {"quantity": dispense_quantity}
            _append_entry(bundle, request)

    for appointment in db.scalars(
        select(Appointment).where(Appointment.profile_id.in_(profile_ids)).order_by(Appointment.starts_at)
    ):
        status = _APPOINTMENT_STATUS.get(appointment.status)
        if status is None:
            raise ValueError(f"unsupported_appointment_status:{appointment.status}")
        details = [appointment.title]
        if appointment.notes:
            details.append(appointment.notes)
        details.append("Patient-entered plan only; no booking confirmation.")
        resource = {
            "resourceType": "Appointment",
            "id": appointment.id,
            "status": status,
            "description": "\n".join(details),
            "start": iso(appointment.starts_at),
            "participant": [{
                "actor": {"reference": patient_ref[appointment.profile_id]},
                "status": "needs-action",
            }],
        }
        _append_entry(bundle, resource)

    for document in db.scalars(
        select(Document).where(Document.profile_id.in_(profile_ids)).order_by(Document.created_at)
    ):
        attachment: dict[str, Any] = {
            "title": document.filename,
            "contentType": document.mime,
            "size": document.size,
        }
        if re.fullmatch(r"[0-9a-fA-F]{64}", document.sha256 or ""):
            attachment["hash"] = base64.b64encode(bytes.fromhex(document.sha256)).decode("ascii")
        resource = {
            "resourceType": "DocumentReference",
            "id": document.id,
            "status": "current",
            "type": {"text": document.doc_type},
            "subject": {"reference": patient_ref[document.profile_id]},
            "date": iso(document.created_at),
            "description": "Metadata only; the document file is not included in this FHIR export.",
            "content": [{"attachment": attachment}],
        }
        _append_entry(bundle, resource)

    for report in db.scalars(
        select(Report).where(Report.profile_id.in_(profile_ids)).order_by(Report.created_at)
    ):
        data = json.dumps(report.content, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        resource = {
            "resourceType": "DocumentReference",
            "id": report.id,
            "status": "current",
            "docStatus": {
                "coding": [{
                    "system": "http://hl7.org/fhir/composition-status",
                    "code": "final" if report.status == "approved" else "preliminary",
                }]
            },
            "type": {"text": "MEDVERSE patient report"},
            "subject": {"reference": patient_ref[report.profile_id]},
            "date": iso(report.created_at),
            "description": "MEDVERSE report content; not a diagnosis.",
            "content": [{
                "attachment": {
                    "contentType": "application/json",
                    "title": "MEDVERSE patient report (not a diagnosis)",
                    "data": base64.b64encode(data).decode("ascii"),
                }
            }],
        }
        _append_entry(bundle, resource)


def build_fhir_r4_bundle(db: Session, profiles: list[Profile]) -> dict[str, Any]:
    bundle: dict[str, Any] = {
        "resourceType": "Bundle",
        "id": uuid4().hex,
        "meta": {"lastUpdated": datetime.now(timezone.utc).isoformat()},
        "type": "collection",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "entry": [],
    }
    _build_resource_entries(db, profiles, bundle)
    return bundle
