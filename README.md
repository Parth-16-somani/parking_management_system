# Parking Management System

Backend for a multi-lot parking system.

**Stack:** FastAPI · PostgreSQL · Redis · Docker · Twilio

## Features
- **JWT authentication** with logout (token blacklist stored in Redis)
- **Role-based access control (RBAC)** – `admin`, `attendant`, `user`
- **Parking lots & sessions** – check-in / check-out, capacity enforcement (row-level locking), fee calculation
- **Redis caching** – live lot availability
- **Automated SMS / WhatsApp alert engine (Twilio)** – background worker sends:
  - entry & exit receipts
  - overstay alerts when a vehicle exceeds its allowed hours
  - capacity alerts to admins when a lot is ≥ 90 % full
  - Redis de-duplication so no one is spammed
- **Docker deployment** – `docker compose up` runs API + PostgreSQL + Redis

## Roles
| Action | admin | attendant | user |
|---|:-:|:-:|:-:|
| Manage users / roles | ✅ | ❌ | ❌ |
| Create / edit / delete lots | ✅ | ❌ | ❌ |
| Vehicle entry / exit | ✅ | ✅ | ❌ |
| View lots & availability | ✅ | ✅ | ✅ |
| View sessions | all | all | own only |
| Trigger alert engine manually | ✅ | ❌ | ❌ |

## Quick start
```bash
git clone <your-repo-url> && cd parking-management-system
cp .env.example .env        # edit SECRET_KEY, admin credentials, Twilio keys
docker compose up --build
```
- API docs (Swagger): http://localhost:8000/docs
- Health check: http://localhost:8000/health

Without Twilio credentials the alert engine runs in **dry-run mode**
(messages are printed in the API logs: `docker compose logs -f api`).

## Try it (curl)
```bash
# 1. Login as admin  (username = email)
TOKEN=$(curl -s -X POST localhost:8000/auth/login \
  -d "username=admin@example.com&password=admin12345" | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 2. Create a lot
curl -X POST localhost:8000/lots -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"name":"Central Mall","location":"Jaipur","capacity":50,"hourly_rate":30}'

# 3. Check a vehicle in (max_hours 0.01 ≈ 36 s so you can see the overstay alert quickly)
curl -X POST localhost:8000/sessions/entry -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"lot_id":1,"plate_number":"RJ14AB1234","notify_phone":"+919876543210","channel":"whatsapp","max_hours":0.01}'

# 4. Run the alert engine now (or wait for the background cycle)
curl -X POST localhost:8000/alerts/run -H "Authorization: Bearer $TOKEN"

# 5. Check out
curl -X POST localhost:8000/sessions/1/exit -H "Authorization: Bearer $TOKEN"
```

## Twilio setup
1. Create a Twilio account → copy **Account SID** and **Auth Token** into `.env`.
2. SMS: buy/verify a Twilio number → `TWILIO_SMS_FROM=+1...`
3. WhatsApp: use the Twilio Sandbox (`whatsapp:+14155238886`); each recipient must first
   send the sandbox join code from their WhatsApp.
4. Trial accounts can only message verified numbers.

## Project structure
```
app/
├── main.py            # app, lifespan (DB init, admin seed, alert loop)
├── config.py          # env settings
├── database.py        # SQLAlchemy engine/session
├── models.py          # User, ParkingLot, ParkingSession
├── schemas.py         # Pydantic models
├── security.py        # password hashing + JWT
├── deps.py            # auth + RBAC dependencies
├── cache.py           # Redis client
├── services.py        # cached availability
├── notifications.py   # Twilio SMS/WhatsApp
├── alert_engine.py    # background overstay/capacity alerts
└── routers/           # auth, users, lots, sessions, alerts
```

## Deploy (demo link)
Any host that runs Docker works (Render, Railway, Fly.io, a VPS). The API needs a PostgreSQL
database and a Redis instance; set `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY` and the Twilio
variables as environment variables. Run **one** API instance, since the alert loop runs inside it.
