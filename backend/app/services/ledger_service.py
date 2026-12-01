from typing import Optional
from sqlalchemy.orm import Session
from app.models.orm import EvidenceLedgerEntry


VALID_CLASSIFICATIONS = {
    "VERIFIED",
    "MODEL DETECTED",
    "ESTIMATED",
    "USER PROVIDED",
    "UNAVAILABLE",
    "REQUIRES VERIFICATION",
}


def add_ledger_entry(
    db: Session,
    incident_id: str,
    observation: str,
    source: str,
    method: str,
    classification: str,
    location_quality: str = "Location Unavailable",
    model_confidence: Optional[float] = None,
    acquisition_or_timestamp: Optional[str] = None,
    verification_status: str = "Requires field verification",
    reference_id: Optional[str] = None,
    is_demo: bool = False,
) -> EvidenceLedgerEntry:
    cls = classification if classification in VALID_CLASSIFICATIONS else "REQUIRES VERIFICATION"
    entry = EvidenceLedgerEntry(
        incident_id=incident_id,
        observation=observation,
        source=source,
        method=method,
        model_confidence=model_confidence,
        location_quality=location_quality,
        acquisition_or_timestamp=acquisition_or_timestamp,
        classification=cls,
        verification_status=verification_status,
        reference_id=reference_id,
        is_demo=is_demo,
    )
    db.add(entry)
    return entry
