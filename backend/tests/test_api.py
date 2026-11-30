"""
Pehchan Unisex Salon & Beauty Parlour - Comprehensive API & Automation Test Suite
"""

import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.db.connection import get_db_connection

client = TestClient(app)


def test_health_check():
    """Verify health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


def test_seo_endpoints():
    """Verify robots.txt and sitemap.xml."""
    rob = client.get("/robots.txt")
    assert rob.status_code == 200
    assert "User-agent" in rob.text

    site = client.get("/sitemap.xml")
    assert site.status_code == 200
    assert "urlset" in site.text


def test_get_categories():
    """Verify fetching service categories."""
    response = client.get("/api/v1/services/categories")
    assert response.status_code == 200
    cats = response.json()
    assert len(cats) >= 5
    assert any(c["slug"] == "hair-styling" for c in cats)


def test_get_services_and_filter():
    """Verify fetching services and category filtering."""
    response = client.get("/api/v1/services")
    assert response.status_code == 200
    servs = response.json()
    assert len(servs) >= 8

    # Test filtering by category
    filter_resp = client.get("/api/v1/services?category_slug=hair-styling")
    assert filter_resp.status_code == 200
    filtered = filter_resp.json()
    assert len(filtered) > 0
    assert all("Hair" in s["name"] or s["category_name"] == "Hair Styling & Cuts" for s in filtered)


def test_get_staff():
    """Verify fetching staff members with availability."""
    response = client.get("/api/v1/staff")
    assert response.status_code == 200
    staff = response.json()
    assert len(staff) >= 4
    assert any("Vikram" in s["name"] for s in staff)
    assert len(staff[0]["availability"]) == 7


def test_slot_calculation():
    """Verify slot calculation for a service."""
    # Get a service id
    serv_resp = client.get("/api/v1/services")
    serv_id = serv_resp.json()[0]["id"]

    # Inquire slots for future date
    target_date = "2026-12-15"
    slot_resp = client.get(f"/api/v1/bookings/slots?service_id={serv_id}&date={target_date}")
    assert slot_resp.status_code == 200
    slot_data = slot_resp.json()
    assert slot_data["date"] == target_date
    assert len(slot_data["slots"]) > 0
    assert any(s["available"] for s in slot_data["slots"])


def test_booking_workflow_and_duplicate_prevention():
    """Test full booking lifecycle, slot reservation, and duplicate booking prevention."""
    import uuid
    serv_resp = client.get("/api/v1/services")
    serv_id = serv_resp.json()[0]["id"]

    import random
    unique_phone = f"+9198{uuid.uuid4().int % 100000000:08d}"
    random_month = random.randint(1, 12)
    random_day = random.randint(10, 28)
    booking_payload = {
        "service_id": serv_id,
        "appointment_date": f"2028-{random_month:02d}-{random_day:02d}",
        "start_time": "11:00",
        "customer_name": "Aarav Mehra",
        "customer_email": "aarav.mehra@example.com",
        "customer_phone": unique_phone,
        "customer_notes": "First time visit, prefer gentle wash"
    }

    # 1. First booking should succeed
    book_resp = client.post("/api/v1/bookings", json=booking_payload)
    assert book_resp.status_code == 201
    booking_data = book_resp.json()
    assert booking_data["status"] == "confirmed"
    assert booking_data["booking_reference"].startswith("PH-")
    assert booking_data["customer_name"] == "Aarav Mehra"
    app_id = booking_data["id"]

    # 2. Tracking booking by reference
    track_resp = client.get(f"/api/v1/bookings/track/{booking_data['booking_reference']}")
    assert track_resp.status_code == 200
    assert track_resp.json()["id"] == app_id

    # 3. Duplicate booking attempt by same customer at overlapping time should be rejected (409)
    dup_resp = client.post("/api/v1/bookings", json=booking_payload)
    assert dup_resp.status_code == 409


def test_admin_authentication_and_dashboard():
    """Test admin login, token generation, and protected dashboard stats."""
    # 1. Invalid login attempt
    bad_login = client.post("/api/v1/auth/login", json={"email": "admin@pehchansalon.com", "password": "WrongPassword"})
    assert bad_login.status_code == 401

    # 2. Successful login with default seed credentials
    good_login = client.post("/api/v1/auth/login", json={"email": "admin@pehchansalon.com", "password": "AdminPehchan@2026"})
    assert good_login.status_code == 200
    token_data = good_login.json()
    assert "access_token" in token_data
    token = token_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 3. Access protected summary
    summary_resp = client.get("/api/v1/admin/summary", headers=headers)
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_appointments"] >= 1
    assert summary["total_customers"] >= 1

    # 4. Access without token should be 401
    unauth_resp = client.get("/api/v1/admin/summary")
    assert unauth_resp.status_code == 401


def test_admin_status_update_and_notifications():
    """Test admin updating booking status to completed and notification log generation."""
    # Login to get token
    login_resp = client.post("/api/v1/auth/login", json={"email": "admin@pehchansalon.com", "password": "AdminPehchan@2026"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Get recent appointment (pick one that is not yet completed to test status transition)
    apps_resp = client.get("/api/v1/admin/appointments", headers=headers)
    assert apps_resp.status_code == 200
    apps = apps_resp.json()
    assert len(apps) > 0
    target_app = next((a for a in apps if a["status"] != "completed"), apps[0])
    target_app_id = target_app["id"]

    # Update status to completed
    patch_resp = client.patch(
        f"/api/v1/admin/appointments/{target_app_id}/status",
        headers=headers,
        json={"status": "completed", "admin_notes": "Service rendered exceptionally well."}
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "completed"
    assert patch_resp.json()["payment_status"] == "paid"

    # Check updated summary has completed revenue
    summary_resp = client.get("/api/v1/admin/summary", headers=headers)
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["completed_revenue"] > 0
    assert summary["completed_appointments"] > 0

    # Check notification logs
    logs_resp = client.get("/api/v1/admin/notification-logs", headers=headers)
    assert logs_resp.status_code == 200
    logs = logs_resp.json()
    assert len(logs) > 0
    assert any(log["appointment_id"] == target_app_id for log in logs)


def test_admin_image_upload():
    """Test admin multipart image file upload endpoint."""
    login_resp = client.post("/api/v1/auth/login", json={"email": "admin@pehchansalon.com", "password": "AdminPehchan@2026"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Upload valid image file (minimal PNG header)
    fake_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4"
    files = {"file": ("test_salon_photo.png", fake_png, "image/png")}
    response = client.post("/api/v1/admin/upload-image", headers=headers, files=files)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["url"].startswith("/assets/images/uploads/")
    assert data["filename"].endswith(".png")

    # Clean up test uploaded file from disk
    import os
    from backend.app.routers.admin import UPLOAD_DIR
    uploaded_file_path = UPLOAD_DIR / data["filename"]
    if os.path.exists(uploaded_file_path):
        os.remove(uploaded_file_path)

    # Upload invalid extension
    bad_files = {"file": ("malicious.exe", b"fake binary content", "application/octet-stream")}
    bad_resp = client.post("/api/v1/admin/upload-image", headers=headers, files=bad_files)
    assert bad_resp.status_code == 400


def test_gallery_service_and_category_filtering():
    """Verify gallery photos can be linked to services and filtered by category/service."""
    login_resp = client.post("/api/v1/auth/login", json={"email": "admin@pehchansalon.com", "password": "AdminPehchan@2026"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Fetch a service id
    serv_resp = client.get("/api/v1/services")
    assert serv_resp.status_code == 200
    target_service = serv_resp.json()[0]
    service_id = target_service["id"]

    # Add a gallery image linked to this service
    gal_payload = {
        "title": "Transformation Test Haircut",
        "category": "hair",
        "service_id": service_id,
        "image_url": "https://images.unsplash.com/photo-1560066984-138dadb4c035",
        "caption": "Precision layers and blow-dry styling",
        "is_bridal_special": False,
        "sort_order": 1
    }
    create_resp = client.post("/api/v1/admin/gallery", headers=headers, json=gal_payload)
    assert create_resp.status_code == 201
    created_img = create_resp.json()
    img_id = created_img["id"]
    assert created_img["service_id"] == service_id
    assert created_img["service_name"] == target_service["name"]
    assert created_img["resolved_service_id"] == service_id

    # Filter gallery by service_id
    gal_by_serv = client.get(f"/api/v1/public/gallery?service_id={service_id}")
    assert gal_by_serv.status_code == 200
    items = gal_by_serv.json()
    assert any(i["id"] == img_id for i in items)
    matched_item = next(i for i in items if i["id"] == img_id)
    assert matched_item["service_name"] == target_service["name"]

    # Filter gallery by category
    gal_by_cat = client.get("/api/v1/public/gallery?category=hair")
    assert gal_by_cat.status_code == 200
    cat_items = gal_by_cat.json()
    assert any(i["id"] == img_id for i in cat_items)
    assert all(i["resolved_service_id"] is not None for i in cat_items)

    # Delete test photo
    del_resp = client.delete(f"/api/v1/admin/gallery/{img_id}", headers=headers)
    assert del_resp.status_code == 204


def test_whatsapp_ticket_and_owner_alert_dispatch():
    """Verify that booking creation dispatches WhatsApp ticket to customer and alert to salon owner (9547422388)."""
    import random
    import uuid

    serv_resp = client.get("/api/v1/services")
    service = serv_resp.json()[0]
    serv_id = service["id"]

    cust_phone = f"+9198{uuid.uuid4().int % 100000000:08d}"
    booking_payload = {
        "service_id": serv_id,
        "appointment_date": f"2029-0{random.randint(1,9)}-{random.randint(10,28)}",
        "start_time": "14:30",
        "customer_name": "Rohan Verma",
        "customer_email": "rohan.verma@example.com",
        "customer_phone": cust_phone,
        "customer_notes": "VIP appointment, test dispatch"
    }

    # 1. Create booking
    book_resp = client.post("/api/v1/bookings", json=booking_payload)
    assert book_resp.status_code == 201
    app_data = book_resp.json()
    app_id = app_data["id"]

    # 2. Check ticket fields returned in response
    assert app_data["whatsapp_ticket_text"] is not None
    assert "OFFICIAL SALON E-TICKET" in app_data["whatsapp_ticket_text"]
    assert "Pehchan Unisex Salon" in app_data["whatsapp_ticket_text"]
    assert app_data["whatsapp_customer_url"] is not None
    assert "9547422388" in app_data["whatsapp_customer_url"]
    assert app_data["whatsapp_owner_url"] is not None
    assert "9509509579" in app_data["whatsapp_owner_url"] or "9547422388" in app_data["whatsapp_owner_url"]
    assert app_data["owner_phone"] in ("919509509579", "9509509579", "9547422388")

    # 3. Verify notification logs in admin audit trail
    login_resp = client.post("/api/v1/auth/login", json={"email": "admin@pehchansalon.com", "password": "AdminPehchan@2026"})
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    logs_resp = client.get("/api/v1/admin/notification-logs", headers=headers)
    assert logs_resp.status_code == 200
    logs = logs_resp.json()

    # Find logs associated with this appointment
    app_logs = [log for log in logs if log.get("appointment_id") == app_id]
    recipients = [log.get("recipient") for log in app_logs]

    # Customer WhatsApp and Owner WhatsApp must both be logged
    assert any("9509509579" in str(r) or "9547422388" in str(r) for r in recipients), f"Owner phone not found in notification logs: {recipients}"
    assert any(cust_phone.replace("+", "") in str(r).replace("+", "") for r in recipients), f"Customer phone {cust_phone} not in logs: {recipients}"

    # 4. Verify that appointment shows up on the Admin appointments endpoint
    admin_apps_resp = client.get("/api/v1/admin/appointments", headers=headers)
    assert admin_apps_resp.status_code == 200
    admin_apps = admin_apps_resp.json()
    assert any(a["id"] == app_id for a in admin_apps)
    matched_app = next(a for a in admin_apps if a["id"] == app_id)
    assert matched_app["customer_name"] == "Rohan Verma"
    assert matched_app["start_time"] == "14:30"



