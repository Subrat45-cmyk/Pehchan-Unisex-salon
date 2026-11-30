# Pehchan Unisex Salon & Beauty Parlour Management System

> **A premium, enterprise-ready unisex salon website, online slot booking engine, and salon owner management system.**

Built with **HTML5, CSS3, Vanilla JavaScript, Python, FastAPI, and Supabase PostgreSQL / SQLite dual-engine**.

---

## 🌟 System Features & Deliverables

### 1. Customer-Facing Luxury Website (14 Public Pages)
- **Home (`index.html`)**: Regal hero section, master stylists highlight, clinical hygiene standards, featured signature rituals, VIP bridal spotlight, special offers, real customer reviews, and floating WhatsApp contact.
- **About Us (`about.html`)**: Salon story, philosophy of identity, 12+ years heritage, and master team profiles.
- **Services (`services.html`)**: Complete service menu with category tabs (Hair Cuts, Keratin & Color, Skin & Facials, Bridal Lounge, Men's Grooming, Nails, Body Spa) and gender filtering (Women, Men, All).
- **Service Details (`service-details.html`)**: Deep dive into individual treatments, duration, pricing, and 1-click booking.
- **Pricing & Rate Card (`pricing.html`)**: Transparent rate card, all-inclusive GST pricing, and custom group booking inquiries.
- **Portfolio Gallery (`gallery.html`)**: Interactive filterable photo gallery with modal lightbox preview.
- **Bridal Makeup Portfolio (`bridal.html`)**: Dedicated luxury showcase for HD airbrush bridal looks, groom makeover suite, pre-wedding preparation rituals, and WhatsApp consultation.
- **Offers & Packages (`offers.html`)**: Festive discount packages, couple spa bundles, validity dates, and instant package claiming.
- **Appointment Booking (`booking.html`)**: Interactive multi-step booking wizard with real-time slot conflict detection, staff selection, zero-friction reservation, instant confirmation slip, and reference tracking.
- **Testimonials (`testimonials.html`)**: Verified client reviews and real-time review submission form.
- **Contact Us (`contact.html`)**: Salon location, opening hours, interactive inquiry form, direct WhatsApp chat, and interactive Google Map.
- **FAQ (`faq.html`)**: Categorized accordion FAQs addressing bookings, cancellations, payments, and sterilization.
- **Privacy Policy (`privacy-policy.html`)**: Comprehensive legal data protection policy.
- **Terms & Conditions (`terms.html`)**: Salon etiquette, arrival guidelines, and cancellation rules.

---

### 2. Salon Owner & Manager Admin Dashboard (`/admin/`)
- **Single-Page Application (SPA)** protected by secure **PBKDF2-HMAC-SHA256** password hashing and **RFC 7519 HMAC-SHA256 JWT** authentication.
- **Overview & Statistics**: Live KPI cards (Today's Bookings, Pending Confirmations, Today's Revenue, Total Customers) and recent bookings table.
- **Appointment Management**: Filter by status (`pending`, `confirmed`, `completed`, `cancelled`, `rescheduled`), live search, 1-click status update, modal for rescheduling date/time/staff, and cancellation logs.
- **Customer CRM**: Complete customer directory with visit counts, registration date, and 1-click direct WhatsApp chat link.
- **Service Menu Management**: Add, edit, price, set duration, and toggle featured treatments.
- **Staff Roster Management**: Add stylists, manage bios, experience, ratings, and weekly shift schedules.
- **Offers & Packages**: Create seasonal discounts, set validity windows, and publish promotional banners.
- **Gallery Manager**: Upload photographs, assign categories, and tag bridal specials.
- **Reviews Moderation**: Approve, reject, or feature reviews on the homepage.
- **Salon Business Settings**: Edit salon name, contact numbers, address, slot intervals, and toggle online bookings.
- **Notification Delivery Audit Trail**: Live log viewer for automated WhatsApp and Email dispatch records.

---

### 3. Business Automation & Real-Time Slot Engine
- **Slot Availability Engine (`backend/app/services/calendar.py`)**:
  - Dynamically computes available slots considering salon opening hours, holidays, staff shifts, service duration, and existing non-overlapping bookings.
  - Prevents duplicate bookings (same customer on overlapping time).
- **Notification Dispatcher (`backend/app/services/notification.py`)**:
  - **WhatsApp Business Cloud API** integration for automated confirmation, reminder, and status update messages.
  - **Email Service (SMTP)** with branded HTML confirmation slips.
  - Development / sandbox failover mode that logs all dispatches to `notification_logs` table for complete auditability without requiring paid third-party accounts during testing.

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | HTML5, CSS3, Vanilla JavaScript (ES6+), FontAwesome 6, Google Fonts (*Cormorant Garamond* & *Montserrat*) |
| **Backend** | Python 3.11+ (local development also tested on Python 3.14), FastAPI, Pydantic, Starlette, Uvicorn |
| **Database** | SQLite out-of-the-box (`backend/app/pehchan_salon.db`); optional Supabase/PostgreSQL SQL schema (`scripts/supabase_schema.sql`) |
| **Security** | PBKDF2-HMAC-SHA256 password hashing, expiring HS256 JWTs, protected admin APIs, Pydantic validation, parameterized SQLite queries |
| **Integrations** | WhatsApp Business Cloud API, SMTP Email, Google Maps Embed |

### Security Controls and Production Readiness

The project has these security-related controls implemented:

- **Admin password storage:** `backend/app/utils/security.py` hashes passwords with PBKDF2-HMAC-SHA256, a random per-password salt, and 100,000 iterations. Password checks use a constant-time comparison.
- **Admin API authentication:** `backend/app/routers/auth.py` issues HS256-signed JWT bearer tokens that expire after 24 hours. Protected admin endpoints validate the token and check that the admin account still exists and is active.
- **Request validation:** FastAPI and Pydantic schemas in `backend/app/models/schemas.py` validate API request data.
- **Database query parameters:** SQLite queries use bound parameters for user-supplied values, rather than building SQL by concatenating those values.

These controls are a starting point, not a security certification or a claim that the app is production-hardened. **Before deploying for a buyer or real customers:**

- Replace the JWT signing key in `backend/app/utils/security.py` with a strong, unique secret loaded from a protected environment or secrets manager. The current implementation has a hard-coded default key; the comment about an environment variable does not mean the code currently reads one.
- Change or remove the published demo admin credentials before deployment. The same initial credentials are present in the README and seeded when the database has no admin user.
- Restrict the wildcard CORS configuration in `backend/app/main.py` to the actual website origin.
- Deploy behind HTTPS/TLS. The local Uvicorn command serves HTTP and does not configure TLS.
- The admin browser stores its bearer token in `localStorage` (`frontend/admin/js/admin.js`); protect the site against script injection and consider a hardened cookie-based session design for a production deployment.

The project does not currently implement or claim multi-factor authentication, login rate limiting, encrypted SQLite storage, or independent security certification. Have the final deployment configuration reviewed and tested before promising a buyer that it is secure.

### What Each Technology Does

- **HTML5** structures the customer-facing pages and admin dashboard.
- **CSS3** styles and makes those pages responsive. Public pages share `frontend/assets/css/style.css`; the admin dashboard has its own `frontend/admin/css/admin.css`.
- **Vanilla JavaScript (ES6+)** implements interactive page behavior and API requests without a frontend framework. Public behavior is in `frontend/assets/js/main.js`; admin behavior is in `frontend/admin/js/admin.js`. Some pages also contain page-specific inline JavaScript.
- **Font Awesome 6** supplies icons through its stylesheet CDN link in the HTML pages.
- **Google Fonts (Cormorant Garamond and Montserrat)** supplies the site's typography through the public stylesheet.
- **Python** runs the API, database logic, booking rules, and notification integrations.
- **FastAPI** defines the REST API and serves the frontend pages and static assets in `backend/app/main.py`.
- **Pydantic** validates API request and response data in `backend/app/models/schemas.py`.
- **Uvicorn** runs the FastAPI application locally.
- **SQLite** stores services, staff, customers, bookings, business settings, and notification logs. Tables and seed data are initialized in `backend/app/db/connection.py`; the local database file is `backend/app/pehchan_salon.db`.
- **Supabase/PostgreSQL SQL** is supplied as a schema in `scripts/supabase_schema.sql`; the running application currently connects to SQLite, not Supabase.
- **PBKDF2-HMAC-SHA256 and HS256 JWT** support admin password hashing and API authentication in `backend/app/utils/security.py`, with login and token verification in `backend/app/routers/auth.py`.
- **HTTPX** is used by the notification service for WhatsApp Cloud API requests and by the test suite for HTTP API checks.
- **WhatsApp Cloud API and SMTP** are optional notification providers implemented in `backend/app/services/notification.py`. Without live credentials, the service logs simulated notifications for development.
- **Pytest** runs the backend API and page-routing tests in `backend/tests/`.

### Feature-to-Technology Map

| Feature | Main technologies | Main implementation |
|---|---|---|
| Public website and page delivery | HTML, CSS, vanilla JavaScript, FastAPI, Uvicorn | `frontend/`; routes and static asset mounts in `backend/app/main.py` |
| Shared navigation, dialogs, formatting, and public-page interactions | JavaScript, CSS | `frontend/assets/js/main.js`, `frontend/assets/css/style.css` |
| Service menu, categories, and service details | JavaScript, FastAPI, Pydantic, SQLite | `backend/app/routers/services.py`; service data is managed in `backend/app/db/connection.py` |
| Staff directory and stylist selection | JavaScript, FastAPI, SQLite | `backend/app/routers/staff.py` |
| Appointment creation, reference lookup, and available time slots | JavaScript, FastAPI, SQLite | `backend/app/routers/bookings.py`, `backend/app/services/calendar.py` |
| Reviews, offers, gallery, and public business settings | JavaScript, FastAPI, SQLite | `backend/app/routers/public_content.py` |
| Admin dashboard, appointment/customer management, and salon content/settings | JavaScript, CSS, FastAPI, JWT, SQLite | `frontend/admin/`; `backend/app/routers/admin.py` |
| Booking confirmations and status notifications | Python, HTTPX, WhatsApp Cloud API, SMTP | `backend/app/services/notification.py` |
| API validation and documentation | Pydantic, FastAPI | `backend/app/models/schemas.py`; `/docs` and `/redoc` |
| Automated API and page checks | Pytest, HTTPX | `backend/tests/` |

### Page-to-File Map

All public pages use `frontend/assets/css/style.css` and load `frontend/assets/js/main.js` for shared interactions. The page file listed below provides its content and may also include page-specific inline JavaScript. API references identify the backend data/features used by the page; pages described as static do not require a page-specific API.

| Page / URL | Page content and behavior | Main files and related API |
|---|---|---|
| Home — `/` | Salon introduction, featured services, team, offers, gallery, and reviews | `frontend/index.html`; shared assets; service, staff, and public-content routers |
| About Us — `/about.html` | Salon story and team information | `frontend/about.html`; shared assets |
| Services — `/services.html` | Service menu, category tabs, and gender filters | `frontend/services.html`; shared assets; `backend/app/routers/services.py` |
| Service Details — `/service-details.html` | Individual treatment details and booking link | `frontend/service-details.html`; shared assets; `backend/app/routers/services.py` |
| Pricing — `/pricing.html` | Static rate card and pricing information | `frontend/pricing.html`; shared assets |
| Gallery — `/gallery.html` | Filterable portfolio and image preview | `frontend/gallery.html`; shared assets; `backend/app/routers/public_content.py` |
| Bridal Lounge — `/bridal.html` | Bridal and groom portfolio and consultation links | `frontend/bridal.html`; shared assets |
| Offers — `/offers.html` | Current salon offers and packages | `frontend/offers.html`; shared assets; `backend/app/routers/public_content.py` |
| Booking — `/booking.html` | Appointment form, staff/service selection, slot availability, and booking reference | `frontend/booking.html`; shared assets; `backend/app/routers/bookings.py`, `backend/app/routers/services.py`, `backend/app/routers/staff.py`, `backend/app/services/calendar.py` |
| Testimonials — `/testimonials.html` | Customer reviews and review submission | `frontend/testimonials.html`; shared assets; `backend/app/routers/public_content.py` |
| Contact — `/contact.html` | Salon contact details, location/map, and inquiry links | `frontend/contact.html`; shared assets |
| FAQ — `/faq.html` | Frequently asked questions and accordion interactions | `frontend/faq.html`; shared assets |
| Privacy Policy — `/privacy-policy.html` | Privacy information | `frontend/privacy-policy.html`; shared assets |
| Terms — `/terms.html` | Salon terms and booking policies | `frontend/terms.html`; shared assets |
| Admin Dashboard — `/admin/` | Login, overview, appointments, customers, services, staff, offers, gallery, reviews, settings, and notification logs | `frontend/admin/index.html`, `frontend/admin/css/admin.css`, `frontend/admin/js/admin.js`; `backend/app/routers/auth.py` and `backend/app/routers/admin.py` |

The public pages are served from `frontend/` by `backend/app/main.py`. Public assets are mounted at `/assets`; the admin page and its CSS/JavaScript are served from `frontend/admin/`.

---

## 🚀 Quick Start & Running Locally

### 1. Prerequisites
- Python 3.11 or newer
- Git
- PowerShell or Command Prompt
- Internet access only when installing dependencies or using external notification services

### 2. Clone and Enter the Project

```powershell
git clone https://github.com/Subrat45-cmyk/Pehchan-Unisex-salon.git
cd "Pehchan-Unisex-salon"
```

### 3. Create and Activate a Virtual Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pytest
```

If PowerShell blocks virtual-environment activation, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 4. Configure Environment Variables

Create a local environment file:

```powershell
Copy-Item .env.example .env
```

The SQLite database is created and seeded automatically. Edit `.env` only when configuring real WhatsApp, SMTP, or application secrets.

### 5. Start the Application

Run this command from the project root:

```powershell
python -m uvicorn backend.app.main:app --env-file .env --host 127.0.0.1 --port 8000 --reload
```

You can stop the server with `Ctrl+C`.

### 6. Open in Browser
- **Public Customer Website**: [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
- **Online Booking Wizard**: [http://127.0.0.1:8000/booking.html](http://127.0.0.1:8000/booking.html)
- **Salon Owner Admin Dashboard**: [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/)
- **Interactive Swagger REST API Docs**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- **ReDoc API Documentation**: [http://127.0.0.1:8000/redoc](http://127.0.0.1:8000/redoc)

---

## 🔐 Default Admin Credentials

| Parameter | Value |
|---|---|
| **Email** | `admin@pehchansalon.com` |
| **Password** | `AdminPehchan@2026` |
| **Role** | Salon Owner (`owner`) |

*(You can change these credentials or add new managers via the admin dashboard settings or environment variables).*

---

## 🧪 Running Automated Tests

Run the full automated test suite from the project root:

```powershell
python -m pytest backend/tests/ -v
```

The suite covers health and SEO routes, authentication, API endpoints, slot calculations, duplicate booking prevention, notifications, and public/admin page routing.

---

## 🗄️ Supabase PostgreSQL Schema

The repository includes a PostgreSQL schema for a future or external Supabase deployment:

1. Create a new Supabase project at [https://supabase.com](https://supabase.com).
2. Open the **SQL Editor** in your Supabase project dashboard.
3. Paste the contents of [`scripts/supabase_schema.sql`](./scripts/supabase_schema.sql) and click **Run**.

The current application code reads from its local SQLite database. `DATABASE_URL` and Supabase keys in `.env.example` are not yet automatically converted into runtime PostgreSQL connections.

---

## 📱 WhatsApp & Email Notification Setup

In [`.env`](file:///d:/Pehchan%20Unisex%20Salon/.env):

```env
# WhatsApp Business Cloud API
WHATSAPP_ENABLED=true
WHATSAPP_PHONE_NUMBER_ID=your_facebook_developer_phone_id
WHATSAPP_ACCESS_TOKEN=your_permanent_system_user_token

# Email SMTP
EMAIL_NOTIFICATIONS_ENABLED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=bookings@pehchansalon.com
SMTP_PASSWORD=your_gmail_app_password
FROM_EMAIL="Pehchan Unisex Salon <bookings@pehchansalon.com>"
```
When mock values are present, notifications are automatically logged to the `notification_logs` table without failing requests.

---

## 📁 Project Directory Structure

```
d:\Pehchan Unisex Salon\
├── backend\
│   ├── app\
│   │   ├── db\
│   │   │   ├── connection.py     # SQLite/Postgres DB connector & auto-seed
│   │   │   └── pehchan_salon.db  # Initialized database
│   │   ├── models\
│   │   │   └── schemas.py        # Pydantic request & response models
│   │   ├── routers\
│   │   │   ├── admin.py          # Admin KPI & CRUD management endpoints
│   │   │   ├── auth.py           # JWT Authentication & RBAC
│   │   │   ├── bookings.py       # Online slot booking & conflict check
│   │   │   ├── public_content.py # Public offers, gallery & reviews
│   │   │   ├── services.py       # Service catalog & categories
│   │   │   └── staff.py          # Staff roster & availability
│   │   ├── services\
│   │   │   ├── calendar.py       # Dynamic conflict-free slot calculation engine
│   │   │   ├── notification.py   # WhatsApp & Email notification dispatcher
│   │   │   └── whatsapp.py       # Official Meta WhatsApp Cloud API & Webhook Service
│   │   ├── utils\
│   │   │   └── security.py       # PBKDF2 hashing & HS256 JWT tokens
│   │   └── main.py               # FastAPI entrypoint, static mounting & SEO
│   └── tests\
│       ├── test_api.py           # Backend API & automation test suite
│       ├── test_pages.py         # Static pages HTTP 200 verification
│       └── test_whatsapp.py      # Meta WhatsApp Cloud API & Webhook tests
├── frontend\
│   ├── admin\
│   │   ├── css\admin.css         # Admin dashboard dark luxury styles
│   │   ├── js\admin.js           # Admin SPA logic & state management
│   │   └── index.html            # Salon Owner Admin Portal
│   ├── assets\
│   │   ├── css\style.css         # Main luxury salon stylesheet
│   │   └── js\main.js            # Core frontend API integration & UI
│   ├── index.html                # 1. Home
│   ├── about.html                # 2. About Us
│   ├── services.html             # 3. Services Menu
│   ├── service-details.html      # 4. Service Details
│   ├── pricing.html              # 5. Pricing Rate Card
│   ├── gallery.html              # 6. Portfolio Gallery
│   ├── bridal.html               # 7. Bridal & Groom Lounge
│   ├── offers.html               # 8. Offers & Packages
│   ├── booking.html              # 9. Appointment Booking Wizard
│   ├── testimonials.html         # 10. Reviews & Testimonials
│   ├── contact.html              # 11. Contact Us & Location Map
│   ├── faq.html                  # 12. FAQ Accordion
│   ├── privacy-policy.html       # 13. Privacy Policy
│   └── terms.html                # 14. Terms and Conditions
├── scripts\
│   └── supabase_schema.sql       # Production Supabase PostgreSQL schema
├── .env                          # Local environment variables
├── .env.example                  # Environment configuration template
└── README.md                     # Comprehensive documentation
```

---

## 📱 Meta WhatsApp Business Cloud API Integration

The system includes a production-ready **Meta WhatsApp Business Cloud API** integration:

### 1. Business Configuration & Routing Rules
- **Business Name**: `PEHCHAN UNISEX SALON & SPA`
- **Business Description**: `Luxury Grooming & Bridal Lounge`
- **Official WhatsApp Sender Number**: `+919547422388` (`WHATSAPP_SENDER_NUMBER=919547422388`)
- **Customer Notification**: Automatically dispatched to the WhatsApp mobile number entered in the booking form.
- **Salon Owner Alert Number**: `+919509509579` (`OWNER_WHATSAPP_NUMBER=919509509579`)
- **Sender Rule**: Both customer e-ticket and salon owner alerts originate from the salon's official number `+919547422388`.

### 2. Approved Meta Message Templates
1. **Customer VIP Pass (`pehchan_customer_booking_confirmation`)**:
   - Variables: `{{1}}` Customer Name, `{{2}}` Booking Ref, `{{3}}` Service, `{{4}}` Date, `{{5}}` Timing, `{{6}}` Duration, `{{7}}` Stylist, `{{8}}` Amount, `{{9}}` Maps URL.
2. **Owner Booking Alert (`pehchan_owner_new_appointment`)**:
   - Variables: `{{1}}` Service, `{{2}}` Timing, `{{3}}` Date, `{{4}}` Customer, `{{5}}` Phone, `{{6}}` Stylist, `{{7}}` Amount, `{{8}}` Notes, `{{9}}` Ref, `{{10}}` Admin URL (`ADMIN_PUBLIC_URL`).

### 3. Webhook Delivery & Status Tracking
- **Challenge Verification**: `GET /api/v1/webhook/whatsapp` handles Meta verification requests (`hub.mode=subscribe`, `hub.verify_token`, `hub.challenge`).
- **Delivery Updates**: `POST /api/v1/webhook/whatsapp` processes real-time delivery receipts (`sent`, `delivered`, `read`, `failed`) and verifies HMAC-SHA256 signatures via `X-Hub-Signature-256`.
- **Admin Audit & Retry**: Real-time delivery badges and manual 1-click retry endpoints in the Admin Dashboard (`POST /api/v1/admin/appointments/{id}/retry-notification`).
- **Dev / Sandbox Mode**: When live Meta credentials are not configured, the system logs simulated dispatches safely without raising exceptions or failing appointments.

