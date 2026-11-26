"""
Pehchan Unisex Salon & Beauty Parlour - Public Content Router
Powers packages, gallery, reviews, and salon information for the public website.
"""

import uuid
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, status
from backend.app.models.schemas import (
    OfferResponse,
    GalleryImageResponse,
    ReviewResponse,
    ReviewCreate,
    BusinessSettingsResponse,
)
from backend.app.db.connection import get_db_connection

router = APIRouter(prefix="/api/v1/public", tags=["Public Website Content"])


@router.get("/settings", response_model=BusinessSettingsResponse)
def get_public_settings():
    """Retrieve salon contact details, operating hours, and location info."""
    conn = get_db_connection()
    try:
        row = conn.execute("SELECT * FROM business_settings LIMIT 1").fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Settings not configured")
        return {
            **dict(row),
            "allow_online_booking": bool(row["allow_online_booking"]),
            "whatsapp_notifications_enabled": bool(row["whatsapp_notifications_enabled"]),
            "email_notifications_enabled": bool(row["email_notifications_enabled"])
        }
    finally:
        conn.close()


@router.get("/offers", response_model=List[OfferResponse])
def get_active_offers():
    """Retrieve all current promotional packages and festive deals."""
    conn = get_db_connection()
    try:
        rows = conn.execute(
            """
            SELECT id, title, slug, badge_text, description, included_services,
                   original_price, discounted_price, discount_percentage, valid_from,
                   valid_until, image_url, is_active
            FROM offers
            WHERE is_active = 1
            ORDER BY discounted_price ASC
            """
        ).fetchall()
        return [{**dict(r), "is_active": bool(r["is_active"])} for r in rows]
    finally:
        conn.close()


def _enrich_gallery_row(data: dict, services: list) -> dict:
    if not data.get("service_id"):
        cat = (data.get("category") or "").lower()
        matched = None
        for s in services:
            sc = (s.get("category_slug") or "").lower()
            if ("hair" in cat and "hair" in sc) or \
               ("nail" in cat and "nail" in sc) or \
               ("skin" in cat and ("skin" in sc or "facial" in sc)) or \
               ("bridal" in cat and ("bridal" in sc or "lounge" in sc)) or \
               ("beard" in cat and ("beard" in sc or "grooming" in sc)) or \
               ("spa" in cat and ("spa" in sc or "wellness" in sc)):
                matched = s
                break
        if not matched and services:
            matched = services[0]
        if matched:
            data["resolved_service_id"] = matched["id"]
            data["service_name"] = matched["name"]
            data["service_slug"] = matched["slug"]
    else:
        data["resolved_service_id"] = data["service_id"]
    data["is_bridal_special"] = bool(data["is_bridal_special"])
    return data


@router.get("/gallery", response_model=List[GalleryImageResponse])
def get_gallery_images(
    category: Optional[str] = Query(None),
    bridal_only: Optional[bool] = Query(False),
    service_id: Optional[str] = Query(None)
):
    """Retrieve portfolio showcase images with category, service, or bridal filters."""
    conn = get_db_connection()
    try:
        # Load active services for fallback resolution
        services = [
            dict(r) for r in conn.execute(
                """
                SELECT s.id, s.name, s.slug, sc.slug AS category_slug
                FROM services s
                LEFT JOIN service_categories sc ON s.category_id = sc.id
                WHERE s.is_active = 1
                ORDER BY s.is_featured DESC, s.sort_order ASC
                """
            ).fetchall()
        ]

        query = """
        SELECT gi.id, gi.title, gi.category, gi.service_id,
               s.name AS service_name, s.slug AS service_slug,
               gi.image_url, gi.thumbnail_url, gi.caption,
               gi.is_bridal_special, gi.sort_order
        FROM gallery_images gi
        LEFT JOIN services s ON gi.service_id = s.id
        WHERE 1=1
        """
        params = []

        if service_id and category:
            query += " AND (gi.service_id = ? OR gi.category LIKE ? OR gi.category = ?)"
            params.extend([service_id, f"%{category.lower()}%", category.lower()])
        elif service_id:
            query += " AND gi.service_id = ?"
            params.append(service_id)
        elif category:
            cat_clean = category.lower().strip()
            if cat_clean in ("hair", "hair-styling", "hair-color-treatments", "hair_styling", "hair_color"):
                query += " AND (gi.category LIKE '%hair%' OR gi.category = 'hair')"
            elif cat_clean in ("skin", "skincare", "skin-care-facials", "facials"):
                query += " AND (gi.category LIKE '%skin%' OR gi.category = 'skincare' OR gi.category LIKE '%facial%')"
            elif cat_clean in ("bridal", "bridal-groom-lounge", "wedding"):
                query += " AND (gi.category LIKE '%bridal%' OR gi.is_bridal_special = 1)"
            elif cat_clean in ("beard", "beard-mens-grooming", "men", "grooming"):
                query += " AND (gi.category LIKE '%beard%' OR gi.category LIKE '%groom%')"
            elif cat_clean in ("nails", "nail", "nail-art-extensions"):
                query += " AND (gi.category LIKE '%nail%')"
            elif cat_clean in ("spa", "body-spa-wellness", "wellness"):
                query += " AND (gi.category LIKE '%spa%' OR gi.category LIKE '%wellness%')"
            else:
                query += " AND (gi.category = ? OR gi.category LIKE ?)"
                params.extend([cat_clean, f"%{cat_clean}%"])

        if bridal_only:
            query += " AND gi.is_bridal_special = 1"

        query += " ORDER BY gi.sort_order ASC, gi.created_at DESC"
        rows = conn.execute(query, params).fetchall()
        return [_enrich_gallery_row(dict(r), services) for r in rows]
    finally:
        conn.close()


@router.get("/reviews", response_model=List[ReviewResponse])
def get_customer_reviews(featured_only: Optional[bool] = Query(False)):
    """Retrieve approved customer reviews."""
    conn = get_db_connection()
    try:
        query = """
        SELECT id, reviewer_name, reviewer_location, rating, comment,
               is_featured, is_approved, created_at
        FROM reviews
        WHERE is_approved = 1
        """
        if featured_only:
            query += " AND is_featured = 1"

        query += " ORDER BY rating DESC, created_at DESC"
        rows = conn.execute(query).fetchall()
        return [
            {
                **dict(r),
                "is_featured": bool(r["is_featured"]),
                "is_approved": bool(r["is_approved"])
            }
            for r in rows
        ]
    finally:
        conn.close()


@router.post("/reviews", response_model=ReviewResponse, status_code=status.HTTP_201_CREATED)
def submit_review(review: ReviewCreate):
    """Submit a client feedback review."""
    conn = get_db_connection()
    try:
        review_id = str(uuid.uuid4())
        # Default approved = 1 so real clients can see their review immediately
        conn.execute(
            """
            INSERT INTO reviews (
                id, reviewer_name, reviewer_location, rating, comment,
                is_featured, is_approved
            ) VALUES (?, ?, ?, ?, ?, 0, 1)
            """,
            (
                review_id,
                review.reviewer_name.strip(),
                review.reviewer_location.strip() if review.reviewer_location else None,
                review.rating,
                review.comment.strip()
            )
        )
        conn.commit()

        row = conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
        return {
            **dict(row),
            "is_featured": bool(row["is_featured"]),
            "is_approved": bool(row["is_approved"])
        }
    finally:
        conn.close()
