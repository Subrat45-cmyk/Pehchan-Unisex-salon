"""
Pehchan Unisex Salon - WhatsApp Cloud API Integration Test Suite
Verifies phone normalization, template parameter extraction, automated dispatches,
customer consent enforcement, webhook challenge & delivery tracking, and admin retries.
"""

import os
import uuid
import random
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.whatsapp import (
    normalize_phone,
    extract_customer_template_parameters,
    extract_owner_template_parameters,
    get_whatsapp_health,
    verify_webhook_signature,
    update_delivery_status,
)
from backend.app.db.connection import get_db_connection

client = TestClient(app)


def test_phone_normalization():
    """Verify standard phone number normalization to Meta WhatsApp format."""
    assert normalize_phone("9547422388") == "919547422388"
    assert normalize_phone("09547422388") == "919547422388"
    assert normalize_phone("+91 95474 22388") == "919547422388"
    assert normalize_phone("+91-95095-09579") == "919509509579"
    assert normalize_phone("9509509579") == "919509509579"
    assert normalize_phone("+919509509579") == "919509509579"
    assert normalize_phone("") == ""


def test_template_parameters_extraction():
    """Verify that templates receive exact dynamic parameters without hardcoded customer data."""
    app_data = {
        "customer_name": "Shrasti Gupta",
        "booking_reference": "PH-20261129-7322",
        "service_name": "Signature HD Bridal Makeup",
        "appointment_date": "2026-11-29",
        "start_time": "15:45",
        "end_time": "19:45",
        "duration_minutes": 240,
        "staff_name": "Rahul Verma",
        "total_price": 12999,
        "customer_phone": "+91 98765 43210",
        "customer_notes": "First time bridal package"
    }

    cust_params = extract_customer_template_parameters(app_data)
    assert len(cust_params) == 9
    assert cust_params[0] == "Shrasti Gupta"
    assert cust_params[1] == "PH-20261129-7322"
    assert cust_params[2] == "Signature HD Bridal Makeup"
    assert cust_params[3] == "2026-11-29"
    assert cust_params[4] == "15:45 - 19:45"
    assert cust_params[5] == "240 Mins"
    assert cust_params[6] == "Rahul Verma"
    assert cust_params[7] == "12,999"
    assert "maps.google.com" in cust_params[8]

    owner_params = extract_owner_template_parameters(app_data)
    assert len(owner_params) == 10
    assert owner_params[0] == "Signature HD Bridal Makeup"
    assert owner_params[1] == "15:45 - 19:45"
    assert owner_params[2] == "2026-11-29"
    assert owner_params[3] == "Shrasti Gupta"
    assert owner_params[4] == "+91 98765 43210"
    assert owner_params[5] == "Rahul Verma"
    assert owner_params[6] == "12,999"
    assert owner_params[7] == "First time bridal package"
    assert owner_params[8] == "PH-20261129-7322"
    assert "/admin" in owner_params[9]


def test_booking_automated_whatsapp_dispatch_with_consent():
    """Verify that booking creation dispatches customer e-ticket and owner alert (919509509579)."""
    serv_resp = client.get("/api/v1/services")
    serv_id = serv_resp.json()[0]["id"]
    cust_phone = f"+9198{uuid.uuid4().int % 100000000:08d}"

    payload = {
        "service_id": serv_id,
        "appointment_date": f"2029-07-{random.randint(10,28)}",
        "start_time": "12:00",
        "customer_name": "Kavita Rao",
        "customer_email": "kavita.rao@example.com",
        "customer_phone": cust_phone,
        "customer_notes": "Automated WhatsApp test",
        "whatsapp_consent": True
    }

    resp = client.post("/api/v1/bookings", json=payload)
    assert resp.status_code == 201
    data = resp.json()

    assert data["whatsapp_consent"] is True
    assert data["customer_wa_status"] in ("sent", "logged")
    assert data["owner_wa_status"] in ("sent", "logged")
    assert data["owner_phone"] == "919509509579"
    assert "9547422388" in data["whatsapp_customer_url"]

    # Check notification logs in DB
    conn = get_db_connection()
    c = conn.cursor()
    c.execute(
        "SELECT recipient, recipient_role, status, template_name FROM notification_logs WHERE appointment_id = ?",
        (data["id"],)
    )
    logs = c.fetchall()
    conn.close()

    assert len(logs) >= 2
    roles = [l["recipient_role"] for l in logs]
    assert "customer" in roles
    assert "owner" in roles

    # Ensure owner recipient is 919509509579
    owner_log = next(l for l in logs if l["recipient_role"] == "owner")
    assert "9509509579" in owner_log["recipient"]


def test_booking_without_whatsapp_consent():
    """Verify that if customer unchecks WhatsApp consent, customer notification is skipped/opted_out."""
    serv_resp = client.get("/api/v1/services")
    serv_id = serv_resp.json()[0]["id"]
    cust_phone = f"+9197{uuid.uuid4().int % 100000000:08d}"

    payload = {
        "service_id": serv_id,
        "appointment_date": f"2029-08-{random.randint(10,28)}",
        "start_time": "16:00",
        "customer_name": "Ananya Sen",
        "customer_email": "ananya.sen@example.com",
        "customer_phone": cust_phone,
        "customer_notes": "No WhatsApp please",
        "whatsapp_consent": False
    }

    resp = client.post("/api/v1/bookings", json=payload)
    assert resp.status_code == 201
    data = resp.json()

    assert data["whatsapp_consent"] is False
    assert data["customer_wa_status"] == "opted_out"
    # Owner still gets alert
    assert data["owner_wa_status"] in ("sent", "logged")


def test_webhook_get_challenge_verification():
    """Verify GET challenge handshake for Meta Webhook verification."""
    # Correct verify token
    resp = client.get("/api/v1/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=pehchan_wa_verify_token&hub.challenge=987654321")
    assert resp.status_code == 200
    assert resp.text == "987654321"

    # Incorrect token
    bad_resp = client.get("/api/v1/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=wrong_token&hub.challenge=987654321")
    assert bad_resp.status_code == 403


def test_webhook_post_delivery_status_tracking():
    """Verify POST webhook updates message delivery status in appointments and logs."""
    # First create an appointment
    serv_resp = client.get("/api/v1/services")
    serv_id = serv_resp.json()[0]["id"]
    cust_phone = f"+9196{uuid.uuid4().int % 100000000:08d}"

    payload = {
        "service_id": serv_id,
        "appointment_date": f"2029-09-{random.randint(10,28)}",
        "start_time": "15:00",
        "customer_name": "Deepak Patel",
        "customer_phone": cust_phone,
        "whatsapp_consent": True
    }
    book_resp = client.post("/api/v1/bookings", json=payload)
    app_data = book_resp.json()
    msg_id = app_data.get("customer_wa_message_id")
    assert msg_id is not None

    # Simulate webhook delivered event from Meta
    webhook_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "123456789",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "statuses": [
                                {
                                    "id": msg_id,
                                    "status": "delivered",
                                    "timestamp": "1732960000",
                                    "recipient_id": "919600000000"
                                }
                            ]
                        }
                    }
                ]
            }
        ]
    }

    post_resp = client.post("/api/v1/webhook/whatsapp", json=webhook_payload)
    assert post_resp.status_code == 200
    assert post_resp.json()["events_processed"] == 1

    # Check that appointment table updated to delivered
    track_resp = client.get(f"/api/v1/bookings/track/{app_data['booking_reference']}")
    assert track_resp.status_code == 200
    assert track_resp.json()["customer_wa_status"] == "delivered"


def test_admin_whatsapp_status_and_retry():
    """Verify admin WhatsApp health endpoint and manual retry notification endpoint."""
    login_resp = client.post("/api/v1/auth/login", json={"email": "admin@pehchansalon.com", "password": "AdminPehchan@2026"})
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # 1. Health endpoint
    status_resp = client.get("/api/v1/admin/whatsapp/status", headers=headers)
    assert status_resp.status_code == 200
    health = status_resp.json()
    assert health["official_sender_number"] == "+919547422388"
    assert health["owner_recipient_number"] == "+919509509579"
    assert health["customer_template"] == "pehchan_customer_booking_confirmation"
    assert health["owner_template"] == "pehchan_owner_new_appointment"

    # 2. Retry endpoint
    serv_resp = client.get("/api/v1/services")
    serv_id = serv_resp.json()[0]["id"]
    unique_phone = f"+9198{uuid.uuid4().int % 100000000:08d}"
    book_resp = client.post("/api/v1/bookings", json={
        "service_id": serv_id,
        "appointment_date": f"2029-10-{random.randint(10,28)}",
        "start_time": "13:30",
        "customer_name": "Varun Kapoor",
        "customer_phone": unique_phone,
        "whatsapp_consent": True
    })
    assert book_resp.status_code == 201
    app_id = book_resp.json()["id"]

    retry_resp = client.post(f"/api/v1/admin/appointments/{app_id}/retry-notification?recipient_role=both", headers=headers)
    assert retry_resp.status_code == 200
    retry_data = retry_resp.json()
    assert retry_data["success"] is True
    assert "customer" in retry_data["results"]
    assert "owner" in retry_data["results"]


def test_ultramsg_gateway_dispatch_and_role_messages(monkeypatch):
    """Verify UltraMsg live gateway sends distinct role-based messages via form-urlencoded POST."""
    import httpx
    from unittest.mock import MagicMock

    captured_calls = []

    class MockResponse:
        status_code = 200
        text = '{"sent": "true", "message": "ok", "id": 998877}'
        def json(self):
            return {"sent": "true", "message": "ok", "id": 998877}

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def post(self, url, data=None, json=None, headers=None):
            captured_calls.append({"url": url, "data": data, "json": json, "headers": headers})
            return MockResponse()

    monkeypatch.setenv("ULTRAMSG_INSTANCE_ID", "instance197917")
    monkeypatch.setenv("ULTRAMSG_TOKEN", "test_ultramsg_tok")
    monkeypatch.setenv("OWNER_WHATSAPP_NUMBER", "919509509579")
    monkeypatch.setattr(httpx, "Client", MockClient)

    health = get_whatsapp_health()
    assert health["gateway_configured"] is True
    assert "UltraMsg" in health["mode"]

    serv_resp = client.get("/api/v1/services")
    serv_id = serv_resp.json()[0]["id"]
    cust_phone = f"+9195{uuid.uuid4().int % 100000000:08d}"

    resp = client.post("/api/v1/bookings", json={
        "service_id": serv_id,
        "appointment_date": f"2029-11-{random.randint(10,28)}",
        "start_time": "11:30",
        "customer_name": "Neha Joshi",
        "customer_phone": cust_phone,
        "customer_notes": "Prefer organic products",
        "whatsapp_consent": True
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["customer_wa_status"] == "sent"
    assert data["owner_wa_status"] == "sent"
    assert data["customer_wa_message_id"] == "998877"
    assert data["owner_wa_message_id"] == "998877"

    # Must have made 2 POST calls to UltraMsg: 1 for customer, 1 for owner
    assert len(captured_calls) == 2
    cust_call = next(c for c in captured_calls if cust_phone in c["data"]["to"])
    owner_call = next(c for c in captured_calls if "+919509509579" in c["data"]["to"])

    assert cust_call["url"] == "https://api.ultramsg.com/instance197917/messages/chat"
    assert cust_call["data"]["token"] == "test_ultramsg_tok"
    assert cust_call["headers"]["content-type"] == "application/x-www-form-urlencoded"
    assert "OFFICIAL SALON E-TICKET" in cust_call["data"]["body"]
    assert "Neha Joshi" in cust_call["data"]["body"]

    assert owner_call["url"] == "https://api.ultramsg.com/instance197917/messages/chat"
    assert owner_call["data"]["token"] == "test_ultramsg_tok"
    assert "NEW APPOINTMENT ALERT" in owner_call["data"]["body"]
    assert "Neha Joshi" in owner_call["data"]["body"]
    assert "Prefer organic products" in owner_call["data"]["body"]
