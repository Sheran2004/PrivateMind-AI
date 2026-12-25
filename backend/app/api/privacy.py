from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, SecretStr

from backend.app.engines.privacy_engine import scan_text


router = APIRouter(
    prefix="/api/v1/privacy",
    tags=["PrivacyGuard"]
)


class PrivacyScanRequest(BaseModel):

    text: SecretStr


@router.post("/scan")
def privacy_scan(request: PrivacyScanRequest):

    text = request.text.get_secret_value()

    if not text.strip():

        raise HTTPException(
            status_code=400,
            detail="Text cannot be empty."
        )

    if len(text) > 100000:

        raise HTTPException(
            status_code=413,
            detail="Text exceeds the scanning limit."
        )

    return scan_text(text)


@router.get("/capabilities")
def privacy_capabilities():

    return {
        "engine": "PrivateMind PrivacyGuard",
        "version": "1.0",
        "processing": "local",
        "detection_method": "rule-based",
        "categories": [
            "AADHAAR",
            "PAN",
            "PHONE",
            "EMAIL",
            "CARD",
            "CREDENTIAL",
            "TOKEN"
        ],
        "automatic_inference_protection": True,
        "output_scanning": True,
        "conversation_history_scanning": True
    }