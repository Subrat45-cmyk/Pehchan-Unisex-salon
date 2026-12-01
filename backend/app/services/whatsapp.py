"""
Pehchan Unisex Salon & Beauty Parlour - Official WhatsApp Business Cloud API Integration
Handles Meta WhatsApp Cloud API messaging, template dispatching, webhook delivery tracking,
idempotency, consent verification, and logging.
"""

import os
import re
import hmac
import hashlib
import uuid
import urllib.parse
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List
import httpx

from backend.app.db.connection import get_db_connection
from backend.app.utils.env_loader import load_env


# Business Constants
BUSINESS_NAME = "PEHCHAN UNISEX SALON & SPA"
BUSINESS_TAGLINE = "Luxury Grooming & Bridal Lounge"
OFFICIAL_SENDER_NUMBER = "919547422388"
DEFAULT_OWNER_NUMBER = "919509509579"
SALON_MAPS_URL = "https://maps.google.com/?q=Pehchan+Unisex+Salon"
DEFAULT_CUSTOMER_TEMPLATE = "pehchan_customer_booking_confirmation"
DEFAULT_OWNER_TEMPLATE = "pehchan_owner_new_appointment"
DEFAULT_API_VERSION = "v19.0"


def _is_real_secret(value: str) -> bool:
    """Return True only if value is non-empty and not a mock/template placeholder."""
    if not value:
        return False
    lower = value.lower()
    if lower.startswith("mock_") or lower.startswith("<your") or "your_" in lower:
        return False
    return True


def get_whatsapp_config() -> Dict[str, Any]:
    """Retrieve WhatsApp Cloud API & Gateway configuration from environment variables."""
    load_env()
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    waba_id = os.getenv("WHATSAPP_BUSINESS_ACCOUNT_ID", "").strip()
    verify_token = os.getenv("WHATSAPP_VERIFY_TOKEN", "").strip()
    app_secret = os.getenv("WHATSAPP_APP_SECRET", "").strip()
    api_version = os.getenv("WHATSAPP_API_VERSION", DEFAULT_API_VERSION).strip()
    sender_number = os.getenv("WHATSAPP_SENDER_NUMBER", OFFICIAL_SENDER_NUMBER).strip()
    owner_number = os.getenv("OWNER_WHATSAPP_NUMBER", DEFAULT_OWNER_NUMBER).strip()
    admin_public_url = os.getenv("ADMIN_PUBLIC_URL", "https://pehchansalon.com/admin").strip()
    customer_template = os.getenv("CUSTOMER_TEMPLATE_NAME", DEFAULT_CUSTOMER_TEMPLATE).strip()
    owner_template = os.getenv("OWNER_TEMPLATE_NAME", DEFAULT_OWNER_TEMPLATE).strip()
    gateway_url = os.getenv("WHATSAPP_GATEWAY_URL", "").strip()
    ultramsg_instance_id = os.getenv("ULTRAMSG_INSTANCE_ID", "").strip()
    ultramsg_token = os.getenv("ULTRAMSG_TOKEN", "").strip()

    # Resolve UltraMsg credentials from explicit env vars or gateway URL
    if not (ultramsg_instance_id and ultramsg_token) and "ultramsg.com" in gateway_url:
        parsed = urllib.parse.urlparse(gateway_url)
        qs = urllib.parse.parse_qs(parsed.query)
        if not ultramsg_token and qs.get("token"):
            ultramsg_token = qs["token"][0].strip()
        path_parts = [p for p in parsed.path.split("/") if p]
        if not ultramsg_instance_id and path_parts:
            ultramsg_instance_id = path_parts[0].strip()

    if ultramsg_instance_id and _is_real_secret(ultramsg_token) and not gateway_url:
        gateway_url = f"https://api.ultramsg.com/{ultramsg_instance_id}/messages/chat"

    ultramsg_configured = bool(_is_real_secret(ultramsg_instance_id) and _is_real_secret(ultramsg_token))
    gateway_configured = bool(ultramsg_configured or (_is_real_secret(gateway_url) and "ultramsg.com" not in gateway_url))
    is_configured = bool(_is_real_secret(token) and _is_real_secret(phone_id))

    return {
        "token": token,
        "phone_id": phone_id,
        "waba_id": waba_id,
        "verify_token": verify_token,
        "app_secret": app_secret,
        "api_version": api_version,
        "sender_number": sender_number,
        "owner_number": owner_number,
        "admin_public_url": admin_public_url,
        "customer_template": customer_template,
        "owner_template": owner_template,
        "gateway_url": gateway_url,
        "ultramsg_instance_id": ultramsg_instance_id,
        "ultramsg_token": ultramsg_token,
        "ultramsg_configured": ultramsg_configured,
        "gateway_configured": gateway_configured,
        "is_configured": is_configured,
    }


def normalize_phone(phone_input: str) -> str:
    """
    Normalizes phone numbers to standard Meta WhatsApp format (digits only with country code, no + or spaces).
    Indian 10-digit mobile numbers are automatically formatted to start with 91.
    """
    if not phone_input:
        return ""
    digits = re.sub(r"\D", "", str(phone_input))
    if not digits:
        return ""

    # 10-digit Indian number: prepend 91
    if len(digits) == 10:
        return f"91{digits}"
    # 11-digit starting with 0: remove 0 and prepend 91
    if len(digits) == 11 and digits.startswith("0"):
        return f"91{digits[1:]}"
    # Already 12-digit starting with 91
    if len(digits) == 12 and digits.startswith("91"):
        return digits
    return digits


def verify_webhook_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    """
    Verifies the HMAC SHA-256 signature sent by Meta in the X-Hub-Signature-256 header.
    If no app_secret is set, returns True to avoid blocking in development.
    """
    config = get_whatsapp_config()
    secret = config["app_secret"]
    if not secret:
        return True
    if not signature_header or not signature_header.startswith("sha256="):
        return False

    expected_signature = signature_header.split("sha256=", 1)[1]
    computed_signature = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected_signature, computed_signature)


def log_notification_record(
    appointment_id: Optional[str],
    recipient: str,
    recipient_role: str,
    message_content: str,
    status: str,
    template_name: Optional[str] = None,
    message_id: Optional[str] = None,
    provider_response: Optional[str] = None
):
    """Save an immutable record in notification_logs table."""
    conn = get_db_connection()
    try:
        conn.execute(
            """
            INSERT INTO notification_logs (
                id, appointment_id, channel, recipient, recipient_role,
                template_name, message_id, subject, message_content,
                status, provider_response
            ) VALUES (?, ?, 'whatsapp', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                appointment_id,
                recipient,
                recipient_role,
                template_name,
                message_id,
                f"WhatsApp {recipient_role.title()} Notification",
                message_content,
                status,
                provider_response
            )
        )
        conn.commit()
    except Exception as e:
        print(f"[Notification Log Error] {e}")
    finally:
        conn.close()


def update_appointment_wa_status(
    appointment_id: str,
    role: str,
    status: str,
    message_id: Optional[str] = None,
    error: Optional[str] = None
):
    """Update WhatsApp status columns in appointments table."""
    conn = get_db_connection()
    try:
        now_str = datetime.now(timezone.utc).isoformat()
        if role == "customer":
            conn.execute(
                """
                UPDATE appointments
                SET customer_wa_status = ?,
                    customer_wa_message_id = COALESCE(?, customer_wa_message_id),
                    customer_wa_error = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (status, message_id, error, now_str, appointment_id)
            )
        elif role == "owner":
            conn.execute(
                """
                UPDATE appointments
                SET owner_wa_status = ?,
                    owner_wa_message_id = COALESCE(?, owner_wa_message_id),
                    owner_wa_error = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (status, message_id, error, now_str, appointment_id)
            )
        conn.commit()
    except Exception as e:
        print(f"[Appointment WA Status Update Error] {e}")
    finally:
        conn.close()


def build_customer_ticket_text(app: Dict[str, Any]) -> str:
    """Renders formatted VIP E-Ticket pass matching template content for display or text fallback."""
    cust_name = app.get("customer_name") or "Valued Guest"
    ref = app.get("booking_reference") or "PH-0000"
    service = app.get("service_name") or "Salon Ritual"
    date_str = app.get("appointment_date") or ""
    start_time = app.get("start_time") or ""
    end_time = app.get("end_time") or ""
    timing = f"{start_time} - {end_time}" if end_time else start_time
    duration = f"{app.get('duration_minutes', 45)} Mins"
    stylist = app.get("staff_name") or "Senior Stylist Assigned"
    price = f"{app.get('total_price', 0):,}" if isinstance(app.get('total_price'), (int, float)) else str(app.get('total_price', 0))

    return (
        f"🎟️ *OFFICIAL SALON E-TICKET & PASS* 🎟️\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"💎 *{BUSINESS_NAME}* 💎\n"
        f"_{BUSINESS_TAGLINE}_\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Hello *{cust_name}*,\n\n"
        f"Your salon appointment has been confirmed!\n\n"
        f"Here is your official booking ticket:\n\n"
        f"🎫 *Booking Reference:* #{ref}\n\n"
        f"💇 *Service / Ritual:* {service}\n\n"
        f"📅 *Date:* {date_str}\n\n"
        f"⏰ *Timing:* {timing}\n\n"
        f"⏳ *Duration:* {duration}\n\n"
        f"👨‍💼 *Stylist / Specialist:* {stylist}\n\n"
        f"💰 *Total Payable at Salon:* ₹{price}\n\n"
        f"📍 *Salon Address:*\n"
        f"Pehchan Unisex Salon, Shop 104-106, Luxury Promenade, High Street Avenue, Near City Centre\n\n"
        f"🗺️ *Google Maps:*\n"
        f"{SALON_MAPS_URL}\n\n"
        f"📞 *Salon Reception:*\n"
        f"+91 95474 22388\n\n"
        f"📋 *Guest Guidelines:*\n\n"
        f"• Please arrive 5–10 minutes before your appointment.\n"
        f"• No prepayment is required unless explicitly stated during booking.\n"
        f"• Payments can be made through UPI / Card / Cash.\n"
        f"• For rescheduling or treatment customization, contact our reception.\n\n"
        f"We look forward to pampering you!"
    )


def build_owner_alert_text(app: Dict[str, Any]) -> str:
    """Renders formatted Owner Booking Alert matching template content."""
    service = app.get("service_name") or "Salon Ritual"
    date_str = app.get("appointment_date") or ""
    start_time = app.get("start_time") or ""
    end_time = app.get("end_time") or ""
    timing = f"{start_time} - {end_time}" if end_time else start_time
    cust_name = app.get("customer_name") or "Valued Guest"
    phone = app.get("customer_phone") or "Not provided"
    stylist = app.get("staff_name") or "Senior Stylist Assigned"
    price = f"{app.get('total_price', 0):,}" if isinstance(app.get('total_price'), (int, float)) else str(app.get('total_price', 0))
    notes = app.get("customer_notes") or "None"
    ref = app.get("booking_reference") or "PH-0000"
    config = get_whatsapp_config()
    admin_url = config["admin_public_url"]

    return (
        f"🔔 *NEW APPOINTMENT ALERT - PEHCHAN SALON* 🔔\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"Someone just booked an appointment on the website!\n\n"
        f"💇 *Service:* {service}\n\n"
        f"⏰ *Timing:* {timing}\n\n"
        f"📅 *Date:* {date_str}\n\n"
        f"👤 *Customer:* {cust_name}\n\n"
        f"📱 *Phone:* {phone}\n\n"
        f"👨‍💼 *Stylist:* {stylist}\n\n"
        f"💰 *Amount:* ₹{price}\n\n"
        f"📝 *Notes:* {notes}\n\n"
        f"🎫 *Reference:* #{ref}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📊 *Open Admin Dashboard to review & manage:*\n\n"
        f"{admin_url}"
    )


def extract_customer_template_parameters(app: Dict[str, Any]) -> List[str]:
    """
    Extracts the 9 parameters for pehchan_customer_booking_confirmation template:
    {{1}}: Customer Name
    {{2}}: Booking Reference (bare reference without leading #)
    {{3}}: Service / Ritual
    {{4}}: Date
    {{5}}: Timing (e.g. "14:30 - 15:15")
    {{6}}: Duration (e.g. "45 Mins")
    {{7}}: Stylist / Specialist
    {{8}}: Total Payable at Salon (e.g. "1,200")
    {{9}}: Google Maps URL
    """
    cust_name = str(app.get("customer_name") or "Valued Guest").strip()
    ref = str(app.get("booking_reference") or "PH-0000").strip().lstrip("#")
    service = str(app.get("service_name") or "Salon Ritual").strip()
    date_str = str(app.get("appointment_date") or "").strip()
    start_time = app.get("start_time") or ""
    end_time = app.get("end_time") or ""
    timing = f"{start_time} - {end_time}" if end_time else start_time
    duration = f"{app.get('duration_minutes', 45)} Mins"
    stylist = str(app.get("staff_name") or "Senior Stylist Assigned").strip()
    price = f"{app.get('total_price', 0):,}" if isinstance(app.get('total_price'), (int, float)) else str(app.get('total_price', 0))

    return [
        cust_name,
        ref,
        service,
        date_str,
        timing,
        duration,
        stylist,
        price,
        SALON_MAPS_URL,
    ]


def extract_owner_template_parameters(app: Dict[str, Any]) -> List[str]:
    """
    Extracts the 10 parameters for pehchan_owner_new_appointment template:
    {{1}}: Service
    {{2}}: Timing
    {{3}}: Date
    {{4}}: Customer Name
    {{5}}: Phone
    {{6}}: Stylist
    {{7}}: Amount
    {{8}}: Notes
    {{9}}: Reference (bare reference without leading #)
    {{10}}: Admin Dashboard URL
    """
    service = str(app.get("service_name") or "Salon Ritual").strip()
    start_time = app.get("start_time") or ""
    end_time = app.get("end_time") or ""
    timing = f"{start_time} - {end_time}" if end_time else start_time
    date_str = str(app.get("appointment_date") or "").strip()
    cust_name = str(app.get("customer_name") or "Valued Guest").strip()
    phone = str(app.get("customer_phone") or "Not provided").strip()
    stylist = str(app.get("staff_name") or "Senior Stylist Assigned").strip()
    price = f"{app.get('total_price', 0):,}" if isinstance(app.get('total_price'), (int, float)) else str(app.get('total_price', 0))
    notes = str(app.get("customer_notes") or "None").strip()
    ref = str(app.get("booking_reference") or "PH-0000").strip().lstrip("#")
    config = get_whatsapp_config()
    admin_url = config["admin_public_url"]

    return [
        service,
        timing,
        date_str,
        cust_name,
        phone,
        stylist,
        price,
        notes,
        ref,
        admin_url,
    ]


def dispatch_template_message(
    to_phone: str,
    template_name: str,
    parameters: List[str],
    language_code: str = "en",
    appointment_id: Optional[str] = None,
    recipient_role: str = "customer",
    fallback_text: Optional[str] = None
) -> Dict[str, Any]:
    """
    Sends an official WhatsApp Business Cloud API template message.
    If credentials are missing or in dev/sandbox mode, safely logs the dispatch without throwing errors.
    Returns status dict: {"success": bool, "status": str, "message_id": Optional[str], "error": Optional[str]}
    """
    normalized_phone = normalize_phone(to_phone)
    config = get_whatsapp_config()

    if not normalized_phone:
        err = "Invalid or empty phone number"
        log_notification_record(
            appointment_id=appointment_id,
            recipient=to_phone,
            recipient_role=recipient_role,
            message_content=fallback_text or f"Template: {template_name}",
            status="failed",
            template_name=template_name,
            provider_response=err
        )
        if appointment_id:
            update_appointment_wa_status(appointment_id, recipient_role, "failed", error=err)
        return {"success": False, "status": "failed", "message_id": None, "error": err}

    # UltraMsg Live WhatsApp Gateway Dispatch (application/x-www-form-urlencoded)
    msg_body = fallback_text or f"Template: {template_name}"
    if config.get("ultramsg_configured"):
        return _send_via_ultramsg(
            instance_id=config["ultramsg_instance_id"],
            token=config["ultramsg_token"],
            normalized_phone=normalized_phone,
            msg_body=msg_body,
            appointment_id=appointment_id,
            recipient_role=recipient_role,
            template_name=template_name,
        )

    # Custom or Third-Party WhatsApp Gateway / Webhook Dispatch (GreenAPI / Custom Gateway)
    if config.get("gateway_configured") and config.get("gateway_url"):
        try:
            gw_url = config["gateway_url"].strip()
            with httpx.Client(timeout=12.0) as client:
                if "green-api.com" in gw_url:
                    chat_id = f"{normalized_phone}@c.us" if not normalized_phone.endswith("@c.us") else normalized_phone
                    gw_payload = {
                        "chatId": chat_id,
                        "message": msg_body
                    }
                else:
                    gw_payload = {
                        "to": normalized_phone,
                        "recipient_role": recipient_role,
                        "template": template_name,
                        "parameters": parameters,
                        "message": msg_body
                    }
                gw_resp = client.post(gw_url, json=gw_payload)
                gw_text = gw_resp.text
                if gw_resp.status_code in (200, 201):
                    msg_id = f"gw_{uuid.uuid4().hex[:10]}"
                    log_notification_record(
                        appointment_id=appointment_id,
                        recipient=normalized_phone,
                        recipient_role=recipient_role,
                        message_content=msg_body,
                        status="sent",
                        template_name=template_name,
                        message_id=msg_id,
                        provider_response=gw_text
                    )
                    if appointment_id:
                        update_appointment_wa_status(appointment_id, recipient_role, "sent", message_id=msg_id)
                    return {"success": True, "status": "sent", "message_id": msg_id, "error": None}
                err_msg = f"Gateway HTTP {gw_resp.status_code}: {gw_text}"
                log_notification_record(
                    appointment_id=appointment_id,
                    recipient=normalized_phone,
                    recipient_role=recipient_role,
                    message_content=msg_body,
                    status="failed",
                    template_name=template_name,
                    provider_response=err_msg
                )
                if appointment_id:
                    update_appointment_wa_status(appointment_id, recipient_role, "failed", error=err_msg)
                return {"success": False, "status": "failed", "message_id": None, "error": err_msg}
        except Exception as gw_err:
            err_msg = f"WhatsApp Gateway Dispatch Error: {gw_err}"
            print(f"[{err_msg}]")
            log_notification_record(
                appointment_id=appointment_id,
                recipient=normalized_phone,
                recipient_role=recipient_role,
                message_content=msg_body,
                status="failed",
                template_name=template_name,
                provider_response=err_msg
            )
            if appointment_id:
                update_appointment_wa_status(appointment_id, recipient_role, "failed", error=err_msg)
            return {"success": False, "status": "failed", "message_id": None, "error": err_msg}

    # Development / Simulated mode if Meta Cloud API credentials not configured
    if not config["is_configured"]:
        sim_id = f"sim_{uuid.uuid4().hex[:12]}"
        sim_note = "Logged (Dev / Sandbox mode - WhatsApp Cloud API credentials not configured in environment)"
        print(f"[{BUSINESS_NAME} WHATSAPP DISPATCH - DEV MODE]\nRole: {recipient_role.upper()}\nTo: {normalized_phone}\nTemplate: {template_name}\nParameters: {parameters}\nSimulated ID: {sim_id}\n" + "-"*50)

        log_notification_record(
            appointment_id=appointment_id,
            recipient=normalized_phone,
            recipient_role=recipient_role,
            message_content=fallback_text or f"Template: {template_name} {parameters}",
            status="logged",
            template_name=template_name,
            message_id=sim_id,
            provider_response=sim_note
        )
        if appointment_id:
            update_appointment_wa_status(appointment_id, recipient_role, "logged", message_id=sim_id)
        return {"success": True, "status": "logged", "message_id": sim_id, "error": None}

    # Live Meta WhatsApp Cloud API Call
    url = f"https://graph.facebook.com/{config['api_version']}/{config['phone_id']}/messages"
    headers = {
        "Authorization": f"Bearer {config['token']}",
        "Content-Type": "application/json",
    }

    body_params = [{"type": "text", "text": str(p)} for p in parameters]
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": normalized_phone,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            "components": [
                {
                    "type": "body",
                    "parameters": body_params
                }
            ]
        }
    }

    try:
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp_text = resp.text

        if resp.status_code in (200, 201):
            data = resp.json()
            message_id = None
            if "messages" in data and len(data["messages"]) > 0:
                message_id = data["messages"][0].get("id")

            log_notification_record(
                appointment_id=appointment_id,
                recipient=normalized_phone,
                recipient_role=recipient_role,
                message_content=fallback_text or f"Template: {template_name}",
                status="sent",
                template_name=template_name,
                message_id=message_id,
                provider_response=resp_text
            )
            if appointment_id:
                update_appointment_wa_status(appointment_id, recipient_role, "sent", message_id=message_id)
            return {"success": True, "status": "sent", "message_id": message_id, "error": None}
        else:
            err_msg = f"Meta API HTTP {resp.status_code}: {resp_text}"
            print(f"[WhatsApp Cloud API Error] {err_msg}")
            log_notification_record(
                appointment_id=appointment_id,
                recipient=normalized_phone,
                recipient_role=recipient_role,
                message_content=fallback_text or f"Template: {template_name}",
                status="failed",
                template_name=template_name,
                provider_response=resp_text
            )
            if appointment_id:
                update_appointment_wa_status(appointment_id, recipient_role, "failed", error=err_msg)
            return {"success": False, "status": "failed", "message_id": None, "error": err_msg}

    except Exception as ex:
        err_msg = f"Network or Dispatch Exception: {str(ex)}"
        print(f"[WhatsApp Dispatch Exception] {err_msg}")
        log_notification_record(
            appointment_id=appointment_id,
            recipient=normalized_phone,
            recipient_role=recipient_role,
            message_content=fallback_text or f"Template: {template_name}",
            status="failed",
            template_name=template_name,
            provider_response=err_msg
        )
        if appointment_id:
            update_appointment_wa_status(appointment_id, recipient_role, "failed", error=err_msg)
        return {"success": False, "status": "failed", "message_id": None, "error": err_msg}


def _send_via_ultramsg(
    instance_id: str,
    token: str,
    normalized_phone: str,
    msg_body: str,
    appointment_id: Optional[str] = None,
    recipient_role: str = "customer",
    template_name: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Dispatch a live WhatsApp message via UltraMsg `/messages/chat` using
    application/x-www-form-urlencoded as required by UltraMsg.
    """
    url = f"https://api.ultramsg.com/{instance_id}/messages/chat"
    payload = {
        "token": token,
        "to": f"+{normalized_phone}",
        "body": msg_body,
        "priority": "10",
    }
    headers = {"content-type": "application/x-www-form-urlencoded"}

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, data=payload, headers=headers)
            resp_text = resp.text

        parsed = {}
        try:
            parsed = resp.json()
        except Exception:
            parsed = {}

        sent_flag = parsed.get("sent")
        is_sent = resp.status_code in (200, 201) and str(sent_flag).lower() == "true" and not parsed.get("error")

        if is_sent:
            msg_id = str(parsed.get("id") or f"um_{uuid.uuid4().hex[:10]}")
            log_notification_record(
                appointment_id=appointment_id,
                recipient=normalized_phone,
                recipient_role=recipient_role,
                message_content=msg_body,
                status="sent",
                template_name=template_name,
                message_id=msg_id,
                provider_response=resp_text,
            )
            if appointment_id:
                update_appointment_wa_status(appointment_id, recipient_role, "sent", message_id=msg_id)
            return {"success": True, "status": "sent", "message_id": msg_id, "error": None}

        err_msg = parsed.get("error") or parsed.get("message") or f"UltraMsg HTTP {resp.status_code}: {resp_text}"
        print(f"[UltraMsg Dispatch Failed] To: +{normalized_phone} | {err_msg}")
        log_notification_record(
            appointment_id=appointment_id,
            recipient=normalized_phone,
            recipient_role=recipient_role,
            message_content=msg_body,
            status="failed",
            template_name=template_name,
            provider_response=resp_text,
        )
        if appointment_id:
            update_appointment_wa_status(appointment_id, recipient_role, "failed", error=str(err_msg))
        return {"success": False, "status": "failed", "message_id": None, "error": str(err_msg)}
    except Exception as ex:
        err_msg = f"UltraMsg Network Exception: {str(ex)}"
        print(f"[UltraMsg Exception] {err_msg}")
        log_notification_record(
            appointment_id=appointment_id,
            recipient=normalized_phone,
            recipient_role=recipient_role,
            message_content=msg_body,
            status="failed",
            template_name=template_name,
            provider_response=err_msg,
        )
        if appointment_id:
            update_appointment_wa_status(appointment_id, recipient_role, "failed", error=err_msg)
        return {"success": False, "status": "failed", "message_id": None, "error": err_msg}


def send_whatsapp_text(
    to_phone: str,
    message: str,
    appointment_id: Optional[str] = None,
    recipient_role: str = "customer",
) -> Dict[str, Any]:
    """
    Sends a plain text WhatsApp update (e.g. status change / reschedule)
    using UltraMsg, configured gateway, Meta Cloud API, or dev mode logging.
    """
    normalized_phone = normalize_phone(to_phone)
    config = get_whatsapp_config()
    if not normalized_phone:
        return {"success": False, "status": "failed", "message_id": None, "error": "Invalid phone"}

    if config.get("ultramsg_configured"):
        return _send_via_ultramsg(
            instance_id=config["ultramsg_instance_id"],
            token=config["ultramsg_token"],
            normalized_phone=normalized_phone,
            msg_body=message,
            appointment_id=appointment_id,
            recipient_role=recipient_role,
            template_name="status_update",
        )

    if config.get("is_configured"):
        url = f"https://graph.facebook.com/{config['api_version']}/{config['phone_id']}/messages"
        headers = {
            "Authorization": f"Bearer {config['token']}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": normalized_phone,
            "type": "text",
            "text": {"body": message},
        }
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.post(url, headers=headers, json=payload)
            status_str = "sent" if resp.status_code in (200, 201) else "failed"
            log_notification_record(
                appointment_id=appointment_id,
                recipient=normalized_phone,
                recipient_role=recipient_role,
                message_content=message,
                status=status_str,
                template_name="status_update",
                provider_response=resp.text,
            )
            return {"success": status_str == "sent", "status": status_str, "message_id": None, "error": None if status_str == "sent" else resp.text}
        except Exception as ex:
            log_notification_record(
                appointment_id=appointment_id,
                recipient=normalized_phone,
                recipient_role=recipient_role,
                message_content=message,
                status="failed",
                template_name="status_update",
                provider_response=str(ex),
            )
            return {"success": False, "status": "failed", "message_id": None, "error": str(ex)}

    sim_id = f"sim_{uuid.uuid4().hex[:12]}"
    log_notification_record(
        appointment_id=appointment_id,
        recipient=normalized_phone,
        recipient_role=recipient_role,
        message_content=message,
        status="logged",
        template_name="status_update",
        message_id=sim_id,
        provider_response="Simulated dispatch in development mode",
    )
    return {"success": True, "status": "logged", "message_id": sim_id, "error": None}


def send_customer_booking_confirmation(app: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sends the official VIP appointment e-ticket to the customer's registered WhatsApp number.
    Checks customer consent: if consent was not given, notification is skipped and recorded as opted_out.
    """
    consent = app.get("whatsapp_consent", 1)
    appointment_id = app.get("id")

    # If customer opted out
    if consent is False or consent == 0:
        if appointment_id:
            update_appointment_wa_status(appointment_id, "customer", "opted_out", error="Customer did not consent to WhatsApp notifications")
        return {"success": True, "status": "opted_out", "message_id": None, "error": "Consent not given"}

    cust_phone = app.get("customer_phone")
    if not cust_phone:
        return {"success": False, "status": "failed", "message_id": None, "error": "No customer phone provided"}

    config = get_whatsapp_config()
    template_name = config["customer_template"]
    parameters = extract_customer_template_parameters(app)
    ticket_text = build_customer_ticket_text(app)

    return dispatch_template_message(
        to_phone=cust_phone,
        template_name=template_name,
        parameters=parameters,
        appointment_id=appointment_id,
        recipient_role="customer",
        fallback_text=ticket_text
    )


def send_owner_new_booking_alert(app: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sends new appointment alert to the salon owner's WhatsApp number (+919509509579).
    """
    config = get_whatsapp_config()
    owner_phone = config["owner_number"] or DEFAULT_OWNER_NUMBER
    template_name = config["owner_template"]
    parameters = extract_owner_template_parameters(app)
    alert_text = build_owner_alert_text(app)
    appointment_id = app.get("id")

    return dispatch_template_message(
        to_phone=owner_phone,
        template_name=template_name,
        parameters=parameters,
        appointment_id=appointment_id,
        recipient_role="owner",
        fallback_text=alert_text
    )


def dispatch_booking_notifications(app: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dispatches both customer e-ticket and salon owner alert for a booking.
    Runs each recipient independently so an error on one never blocks the other.
    """
    try:
        cust_res = send_customer_booking_confirmation(app)
    except Exception as ex:
        cust_res = {"success": False, "status": "failed", "message_id": None, "error": str(ex)}

    try:
        owner_res = send_owner_new_booking_alert(app)
    except Exception as ex:
        owner_res = {"success": False, "status": "failed", "message_id": None, "error": str(ex)}

    return {
        "customer_notification": cust_res,
        "owner_notification": owner_res
    }


def update_delivery_status(message_id: str, status: str, error_detail: Optional[str] = None) -> bool:
    """
    Updates the delivery status of a message based on incoming WhatsApp Webhook events.
    Status can be: 'sent', 'delivered', 'read', 'failed'.
    """
    if not message_id:
        return False

    conn = get_db_connection()
    try:
        now_str = datetime.now(timezone.utc).isoformat()

        # Update in notification_logs
        conn.execute(
            """
            UPDATE notification_logs
            SET status = ?,
                provider_response = COALESCE(?, provider_response)
            WHERE message_id = ?
            """,
            (status, error_detail, message_id)
        )

        # Update customer WA status if matches
        conn.execute(
            """
            UPDATE appointments
            SET customer_wa_status = ?,
                customer_wa_error = COALESCE(?, customer_wa_error),
                updated_at = ?
            WHERE customer_wa_message_id = ?
            """,
            (status, error_detail, now_str, message_id)
        )

        # Update owner WA status if matches
        conn.execute(
            """
            UPDATE appointments
            SET owner_wa_status = ?,
                owner_wa_error = COALESCE(?, owner_wa_error),
                updated_at = ?
            WHERE owner_wa_message_id = ?
            """,
            (status, error_detail, now_str, message_id)
        )

        conn.commit()
        return True
    except Exception as e:
        print(f"[Update Delivery Status Error] {e}")
        return False
    finally:
        conn.close()


def get_whatsapp_health() -> Dict[str, Any]:
    """Returns configuration health status for admin settings dashboard."""
    cfg = get_whatsapp_config()
    if cfg["ultramsg_configured"]:
        mode = f"Live UltraMsg Gateway ({cfg['ultramsg_instance_id']})"
    elif cfg["gateway_configured"]:
        mode = "Live Custom WhatsApp Gateway"
    elif cfg["is_configured"]:
        mode = "Live Meta Cloud API"
    else:
        mode = "Development / Sandbox Simulation"

    return {
        "business_name": BUSINESS_NAME,
        "official_sender_number": f"+{cfg['sender_number']}",
        "owner_recipient_number": f"+{cfg['owner_number']}",
        "cloud_api_configured": cfg["is_configured"],
        "gateway_configured": cfg["ultramsg_configured"] or cfg["gateway_configured"],
        "ultramsg_instance_id": cfg["ultramsg_instance_id"] if cfg["ultramsg_configured"] else None,
        "api_version": cfg["api_version"],
        "phone_number_id_set": bool(cfg["phone_id"]),
        "access_token_set": bool(cfg["token"]),
        "verify_token_set": bool(cfg["verify_token"]),
        "app_secret_set": bool(cfg["app_secret"]),
        "admin_public_url": cfg["admin_public_url"],
        "customer_template": cfg["customer_template"],
        "owner_template": cfg["owner_template"],
        "mode": mode,
    }
