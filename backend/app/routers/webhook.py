"""
WhatsApp Cloud API Webhook Router for Pehchan Unisex Salon.
Handles Meta Webhook Challenge Verification (GET) and Delivery Status Events (POST).
"""

from fastapi import APIRouter, Request, Query, Header, HTTPException, Response
from fastapi.responses import PlainTextResponse
from typing import Optional, Dict, Any

from backend.app.services.whatsapp import (
    get_whatsapp_config,
    verify_webhook_signature,
    update_delivery_status,
)

router = APIRouter(prefix="/api/v1/webhook", tags=["Webhook"])


@router.get("/whatsapp")
async def verify_whatsapp_webhook(
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """
    Endpoint for Meta Webhook URL verification.
    Meta makes a GET request with hub.mode=subscribe, hub.verify_token, and hub.challenge.
    """
    config = get_whatsapp_config()
    expected_verify_token = config["verify_token"]

    # In dev mode, if verify token isn't configured, allow 'pehchan_wa_verify_token'
    if not expected_verify_token:
        expected_verify_token = "pehchan_wa_verify_token"

    if hub_mode == "subscribe" and hub_verify_token == expected_verify_token:
        print("[WhatsApp Webhook] Challenge verification successful.")
        return PlainTextResponse(content=hub_challenge or "", status_code=200)

    print(f"[WhatsApp Webhook] Verification failed. Received token: '{hub_verify_token}' vs Expected: '{expected_verify_token}'")
    raise HTTPException(status_code=403, detail="Verification token mismatch or invalid hub.mode")


@router.post("/whatsapp")
async def receive_whatsapp_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(None, alias="X-Hub-Signature-256")
):
    """
    Receives incoming WhatsApp events from Meta: message delivery receipts (sent, delivered, read, failed).
    Verifies HMAC SHA-256 signature if app secret is configured.
    """
    raw_body = await request.body()

    # Verify signature
    if not verify_webhook_signature(raw_body, x_hub_signature_256):
        raise HTTPException(status_code=403, detail="Invalid HMAC-SHA256 signature")

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    # Parse delivery status updates
    entries = payload.get("entry", [])
    processed_count = 0

    for entry in entries:
        changes = entry.get("changes", [])
        for change in changes:
            value = change.get("value", {})
            statuses = value.get("statuses", [])
            for st in statuses:
                message_id = st.get("id")
                status = st.get("status")  # sent, delivered, read, failed
                error_detail = None
                if "errors" in st and len(st["errors"]) > 0:
                    err_info = st["errors"][0]
                    error_detail = f"Code {err_info.get('code')}: {err_info.get('title', '')} - {err_info.get('message', '')}"

                if message_id and status:
                    update_delivery_status(message_id, status, error_detail)
                    processed_count += 1

    return {"status": "ok", "events_processed": processed_count}
