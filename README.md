# Vehicle Parking Management System – Python Flask Backend

RESTful backend API for the Vehicle Parking Management System built with **Python 3**, **Flask**, **Flask-SQLAlchemy**, **PyMySQL (XAMPP MySQL)**, **Flask-JWT-Extended**, **Flask-CORS**, and **Werkzeug** password hashing.

---

## Project Structure

```text
vehicleparking-backend/
├── app/
│   ├── __init__.py              # Application factory, JWT blocklist callbacks, CLI commands
│   ├── config.py                # Environment-based configuration (dev, testing, prod)
│   ├── extensions.py            # SQLAlchemy, JWTManager, CORS instances
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py              # users table
│   │   ├── token_blocklist.py   # token_blocklist table (logout revocation)
│   │   ├── vehicle.py           # vehicles table
│   │   ├── slot.py              # parking_slots table
│   │   ├── booking.py           # bookings table
│   │   └── payment.py           # payments table
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── health_routes.py     # / and /api/health
│   │   ├── auth_routes.py       # /api/auth/*
│   │   ├── vehicle_routes.py    # /api/vehicles/*
│   │   ├── slot_routes.py       # /api/slots/*
│   │   ├── booking_routes.py    # /api/bookings/*
│   │   ├── payment_routes.py    # /api/payments/*
│   │   └── admin_routes.py      # /api/admin/*
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth_service.py
│   │   ├── vehicle_service.py
│   │   ├── slot_service.py
│   │   ├── booking_service.py
│   │   ├── payment_service.py
│   │   └── dashboard_service.py
│   └── utils/
│       ├── __init__.py
│       ├── decorators.py        # @auth_required, @role_required, @admin_required
│       ├── errors.py            # Domain exceptions & global JSON error handlers
│       ├── responses.py         # Standard success_response / error_response builders
│       └── validators.py        # Email, phone, password, vehicle plate, datetime validators
├── sql/
│   └── schema.sql               # MySQL DDL script for all tables and constraints
├── tests/
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_vehicles.py
│   ├── test_slots.py
│   ├── test_bookings_payments.py
│   └── test_admin_dashboard.py
├── .env.example
├── .gitignore
├── requirements.txt
└── run.py
```

---

## 1. MySQL (XAMPP) Database Setup

1. Open **XAMPP Control Panel** and start **MySQL** (port `3306`).
2. Create the database and tables using either option:

### Option A — Import `sql/schema.sql` via phpMyAdmin or MySQL CLI
- In phpMyAdmin (`http://localhost/phpmyadmin`), open the **SQL** or **Import** tab and run `sql/schema.sql`.
- Or run via XAMPP MySQL CLI:
  ```powershell
  C:\xampp\mysql\bin\mysql.exe -u root < sql\schema.sql
  ```

### Option B — Create DB in MySQL and let Flask-SQLAlchemy create tables
```sql
CREATE DATABASE IF NOT EXISTS vehicle_parking_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```
Then run:
```powershell
flask --app run init-db
```

---

## 2. Environment Configuration

Copy `.env.example` to `.env` (already created locally for XAMPP defaults) and set your secrets and credentials:

```env
FLASK_APP=run.py
FLASK_ENV=development
FLASK_DEBUG=1
HOST=0.0.0.0
PORT=5000

SECRET_KEY=<strong-random-secret>
JWT_SECRET_KEY=<strong-random-jwt-secret>
JWT_ACCESS_TOKEN_EXPIRES_HOURS=24

DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=vehicle_parking_db

CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:5500,http://localhost:5173,*
```

---

## 3. Running in VS Code

1. Open `d:\implemention\vehicleparking-backend` in **VS Code**.
2. Open the integrated terminal (`Ctrl + \``) and activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   *(If you need to create it from scratch: `python -m venv .venv`, activate it, then `pip install -r requirements.txt`.)*
3. Select the `.venv` Python interpreter in VS Code (`Ctrl+Shift+P` -> **Python: Select Interpreter** -> `.\.venv\Scripts\python.exe`).
4. Ensure XAMPP **MySQL** is running.
5. Seed an admin account (set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env` or your terminal session):
   ```powershell
   $env:ADMIN_EMAIL="admin@parking.local"
   $env:ADMIN_PASSWORD="YourStrongAdminPassword"
   flask --app run seed-admin
   flask --app run seed-slots
   ```
6. Start the Flask development server:
   ```powershell
   python run.py
   ```
   The API will listen on `http://127.0.0.1:5000`.
7. Verify health:
   Open `http://127.0.0.1:5000/api/health` in your browser or run:
   ```powershell
   Invoke-RestMethod http://127.0.0.1:5000/api/health
   ```

---

## 4. API Response Format

All endpoints return consistent JSON envelopes:

**Success:**
```json
{
  "success": true,
  "message": "Description",
  "data": { ... },
  "meta": { "count": 1 }
}
```

**Error:**
```json
{
  "success": false,
  "message": "Human-readable error reason",
  "error": "ERROR_CODE"
}
```

Protected routes require the header:
```http
Authorization: Bearer <access_token>
```

---

## 5. API Endpoint Documentation

### Health
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/` | Public | API service metadata |
| `GET` | `/api/health` | Public | Verifies API + MySQL connectivity (`SELECT 1`) |

### Authentication (`/api/auth`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register` | Public | Register user (`full_name`, `email`, `phone`, `password`) |
| `POST` | `/api/auth/login` | Public | Login user or admin (`email`, `password`) |
| `POST` | `/api/auth/admin/login` | Public | Admin-only login (returns `403` for non-admin users) |
| `POST` | `/api/auth/logout` | JWT | Revoke current JWT token in `token_blocklist` |
| `GET` | `/api/auth/me` | JWT | Get authenticated user profile |
| `PUT` | `/api/auth/me` | JWT | Update `full_name` and/or `phone` |
| `PUT` | `/api/auth/change-password` | JWT | Change password (`current_password`, `new_password`) |

### Vehicles (`/api/vehicles`)
Supported `vehicle_type` values: `two_wheeler`, `four_wheeler`, `ev`, `heavy` (aliases accepted: `bike`, `car`, `suv`, `electric`, `truck`).

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/vehicles` | JWT | Register a vehicle (`vehicle_number`, `vehicle_type`, `brand`, `model`, `color`) |
| `GET` | `/api/vehicles` | JWT | List user's vehicles (admins see all; filters: `user_id`, `vehicle_type`, `search`) |
| `GET` | `/api/vehicles/<id>` | JWT | Get vehicle details |
| `PUT` | `/api/vehicles/<id>` | JWT | Update vehicle details |
| `DELETE` | `/api/vehicles/<id>` | JWT | Delete vehicle (blocked if pending/approved booking exists) |

### Parking Slots (`/api/slots`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/slots` | Public | List slots (filters: `status`, `vehicle_type`, `floor`, `zone`, `is_active`, `start_time`, `end_time`) |
| `GET` | `/api/slots/availability` | Public | Available/occupied/maintenance counts grouped by `vehicle_type` |
| `GET` | `/api/slots/<id>` | Public | Get single parking slot |
| `POST` | `/api/slots` | Admin | Create slot (`slot_code`, `vehicle_type`, `hourly_rate`, `floor`, `zone`, `status`) |
| `PUT` | `/api/slots/<id>` | Admin | Update slot details/status |
| `DELETE` | `/api/slots/<id>` | Admin | Delete slot (blocked if pending/approved booking exists) |

### Bookings (`/api/bookings`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/bookings/check-availability` | JWT | Check slot/vehicle overlap and fee estimate (`slot_id`, `start_time`, `end_time`, optional `vehicle_id`) |
| `POST` | `/api/bookings` | JWT | Book a slot (`vehicle_id`, `slot_id`, `start_time`, `end_time`, optional `notes`); generates `PKG-...` code |
| `GET` | `/api/bookings` | JWT | List user's bookings (admins see all; filters: `status`, `slot_id`, `user_id`) |
| `GET` | `/api/bookings/<id_or_code>` | JWT | Get booking by numeric `id` or `booking_code` |
| `PATCH` / `POST` | `/api/bookings/<id>/approve` | Admin | Approve pending booking (re-checks availability to prevent double booking) |
| `PATCH` / `POST` | `/api/bookings/<id>/reject` | Admin | Reject pending booking |
| `PATCH` / `POST` | `/api/bookings/<id>/cancel` | JWT | Cancel pending/approved booking (refunds paid payment & releases slot) |
| `PATCH` / `POST` | `/api/bookings/<id>/complete` | JWT | Complete approved booking and release slot |

### Payments (`/api/payments`)
Supported `payment_method` values: `card`, `upi`, `cash`, `netbanking`, `wallet`.

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `POST` | `/api/payments/calculate` | JWT | Calculate fee for `booking_id` or (`slot_id`, `start_time`, `end_time`) |
| `POST` | `/api/payments` | JWT | Pay for a booking (`booking_id`, `payment_method`, optional `payment_status`) |
| `GET` | `/api/payments` | JWT | Payment history (user's own or all for admin; filter `payment_status`) |
| `GET` | `/api/payments/<id>` | JWT | Get single payment record |
| `GET` | `/api/payments/booking/<booking_id>` | JWT | Get payment for a specific booking |
| `PATCH` | `/api/payments/<id>/status` | Admin | Update payment status (`pending`, `paid`, `failed`, `refunded`) |

### Admin Dashboard (`/api/admin`)
| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/admin/dashboard` | Admin | Totals for users, vehicles, slots, bookings, pending requests, and revenue summary |
| `GET` | `/api/admin/users` | Admin | List registered users (optional `?role=user|admin`) |
| `PATCH` | `/api/admin/users/<id>/status` | Admin | Activate or deactivate user (`{"is_active": false}`) |

---

## 6. Connecting Your Existing Frontend

1. Set your frontend API base URL to `http://127.0.0.1:5000/api` (or `http://localhost:5000/api`).
2. Add your frontend dev server origin (e.g., `http://localhost:3000`, `http://localhost:5173`, `http://127.0.0.1:5500`) to `CORS_ORIGINS` in `.env`.
3. Store `data.access_token` returned from `/api/auth/login`, `/api/auth/admin/login`, or `/api/auth/register` in `localStorage` (or state/memory) and pass it in the `Authorization` header:

```javascript
const API_BASE = "http://127.0.0.1:5000/api";

async function apiRequest(path, { method = "GET", body, token } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  const payload = await response.json();
  if (!response.ok || !payload.success) {
    throw new Error(payload.message || "Request failed");
  }
  return payload;
}
```

4. Send booking timestamps in ISO-8601 format, e.g. `"2026-12-20T10:00:00"`.

---

## 7. Running Automated Tests

Run with SQLite (in-memory, fast):
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Run against XAMPP MySQL (after creating `vehicle_parking_test_db`):
```powershell
$env:TEST_DATABASE_URL="mysql+pymysql://root:@127.0.0.1:3306/vehicle_parking_test_db?charset=utf8mb4"
.\.venv\Scripts\python.exe -m pytest -v
```
