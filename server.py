from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, Dict, Any
from datetime import datetime
import re

app = FastAPI(title="Barbershop Training API", version="1.1.0")

# ---------- Models ----------
class ErrorPayload(BaseModel):
    code: str
    message: str
    details: Optional[dict] = None

class Account(BaseModel):
    account_id: str
    name: str
    phone: str
    rewards_balance: int
    tier: Optional[str] = "Basic"

class Appointment(BaseModel):
    appointment_id: str
    # Optional to allow appointments not associated with any account
    account_id: Optional[str] = None
    barber: str
    starts_at: datetime
    duration_minutes: int = 45
    status: str = "scheduled"  # scheduled | cancelled

# ---------- Fake Data Store ----------
ACCOUNTS: Dict[str, Account] = {}
APPOINTMENTS: Dict[str, Appointment] = {}

PHONE_INDEX: Dict[str, str] = {}  # last10 -> account_id


def normalize_phone(p: str) -> str:
    digits = re.sub(r"\D", "", p or "")
    return digits[-10:] if len(digits) >= 10 else digits


def create_dynamic_date(base_date: datetime, reference_date: datetime = datetime(2025, 10, 16)) -> datetime:
    """
    Create a dynamic date by adjusting the base_date relative to the current date.
    The reference_date (Oct 16, 2025) is used as the original reference point.
    """
    # Calculate the difference between the base_date and reference_date
    time_diff = base_date - reference_date
    
    # Apply the same difference to the current date
    current_date = datetime.now()
    return current_date + time_diff


# ---------- Seed (Oct 6 – Nov 6, 2025) ----------
def add_account(account_id: str, name: str, phone: str, rewards: int, tier: str = "Basic") -> Account:
    acc = Account(account_id=account_id, name=name, phone=phone, rewards_balance=rewards, tier=tier)
    ACCOUNTS[account_id] = acc
    PHONE_INDEX[normalize_phone(phone)] = account_id
    return acc

def add_appt(
    appointment_id: str,
    barber: str,
    starts_at: datetime,
    account_id: Optional[str] = None,
    duration_minutes: int = 45,
    status: str = "scheduled",
) -> Appointment:
    appt = Appointment(
        appointment_id=appointment_id,
        account_id=account_id,
        barber=barber,
        starts_at=starts_at,
        duration_minutes=duration_minutes,
        status=status,
    )
    APPOINTMENTS[appointment_id] = appt
    return appt

def seed_data():
    """Seed a richer set of fixtures for October 6 – November 6, 2025.
    Scenarios covered:
      - Multiple future appts per account (disambiguation)
      - Same-day multiple appts
      - Overlapping appts
      - Already-cancelled appt
      - Different durations
      - Boundary dates (Oct 6 and Nov 6)
      - Unassigned (no account) appointments
    """
    ACCOUNTS.clear()
    APPOINTMENTS.clear()
    PHONE_INDEX.clear()

    # ---- Accounts ----
    a1 = add_account("ACCT-1001", "Sam Booker", "+1 (415) 555-0101", rewards=120, tier="Gold")
    a2 = add_account("ACCT-1002", "Jamie Fade", "(212) 555-0199", rewards=40)
    a3 = add_account("ACCT-1003", "Riley Taper", "+1-617-555-0112", rewards=85, tier="Silver")
    a4 = add_account("ACCT-1004", "Alex Trim", "+1 (206) 555-0133", rewards=10)
    a5 = add_account("ACCT-1005", "Casey Buzz", "+1 (303) 555-0144", rewards=230, tier="Platinum")
    a6 = add_account("ACCT-1006", "Jordan Clip", "+1 (702) 555-0166", rewards=0)

    # Helper for UTC-naive datetimes (consistent with the rest of the app)
    def dt(y, m, d, hh, mm=0):
        return datetime(y, m, d, hh, mm)

    # ---- Appointments (dynamically adjusted from 2025-10-06 to 2025-11-06) ----
    # Window edges (belong to a1)
    add_appt("APPT-3001", "Ava", create_dynamic_date(dt(2025, 10, 6, 9)),  account_id=a1.account_id)     # boundary start
    add_appt("APPT-3002", "Leo", create_dynamic_date(dt(2025, 11, 6, 16)), account_id=a1.account_id)     # boundary end

    # Multiple future appts for a2
    add_appt("APPT-3003", "Maya", create_dynamic_date(dt(2025, 10, 10, 11)), account_id=a2.account_id)
    add_appt("APPT-3004", "Ben",  create_dynamic_date(dt(2025, 10, 18, 14)), account_id=a2.account_id)
    add_appt("APPT-3005", "Nina", create_dynamic_date(dt(2025, 10, 24, 10)), account_id=a2.account_id, duration_minutes=30)

    # Same-day doubles for a3
    add_appt("APPT-3006", "Ava", create_dynamic_date(dt(2025, 10, 15, 9)),  account_id=a3.account_id)
    add_appt("APPT-3007", "Leo", create_dynamic_date(dt(2025, 10, 15, 17)), account_id=a3.account_id)

    # Overlapping appts for a4
    add_appt("APPT-3008", "Maya", create_dynamic_date(dt(2025, 10, 20, 13)),    account_id=a4.account_id)
    add_appt("APPT-3009", "Maya", create_dynamic_date(dt(2025, 10, 20, 13,15)), account_id=a4.account_id)  # overlaps 3008

    # Already-cancelled (a5)
    add_appt("APPT-3010", "Ben",  create_dynamic_date(dt(2025, 10, 28, 12)), account_id=a5.account_id, status="cancelled")

    # Different duration + barber variety (a5)
    add_appt("APPT-3011", "Nina", create_dynamic_date(dt(2025, 11, 2, 9)), account_id=a5.account_id, duration_minutes=60)

    # Straightforward one to cancel in demos (a6)
    add_appt("APPT-3012", "Ava", create_dynamic_date(dt(2025, 10, 12, 16)), account_id=a6.account_id)

    # ---- Unassigned appointments (no account) ----
    # Useful for flows where the user has a confirmation code but no account
    add_appt("APPT-U4001", "Ava",  create_dynamic_date(dt(2025, 10, 9,  10)))          # unassigned
    add_appt("APPT-U4002", "Nina", create_dynamic_date(dt(2025, 10, 19, 15)), duration_minutes=30)
    add_appt("APPT-U4003", "Maya", create_dynamic_date(dt(2025, 10, 29, 11)))
    add_appt("APPT-U4004", "Leo",  create_dynamic_date(dt(2025, 11, 5,  18)))          # near window end

seed_data()

# ---------- Helpers ----------
def err(status: int, code: str, message: str, details: Optional[dict] = None):
    raise HTTPException(
        status_code=status,
        detail={"error": ErrorPayload(code=code, message=message, details=details).dict()},
    )

def find_account_by_phone(phone: str) -> Account:
    if not phone:
        err(400, "BAD_REQUEST", "Query parameter 'phone' is required")
    key = normalize_phone(phone)
    if len(key) < 10:
        err(400, "INVALID_PHONE", "Provide at least 10 digits for phone")
    account_id = PHONE_INDEX.get(key)
    if not account_id:
        err(404, "ACCOUNT_NOT_FOUND", f"No account for phone ending {key}")
    return ACCOUNTS[account_id]

# ---------- Endpoints ----------
@app.get("/account", response_model=Account)
async def get_account(phone: str = Query(..., description="Phone number")):
    return find_account_by_phone(phone)

@app.get("/appointments")
async def get_appointments(
    phone: Optional[str] = None, 
    account_id: Optional[str] = None,
    appointment_id: Optional[str] = None
) -> Dict[str, Any]:
    # Count how many parameters are provided
    provided_params = sum([bool(phone), bool(account_id), bool(appointment_id)])
    
    if provided_params == 0:
        err(400, "BAD_REQUEST", "Provide either 'phone', 'account_id', or 'appointment_id'")
    elif provided_params > 1:
        err(400, "BAD_REQUEST", "Provide only one of: 'phone', 'account_id', or 'appointment_id'")

    # Handle appointment_id lookup
    if appointment_id:
        appt = APPOINTMENTS.get(appointment_id)
        if not appt:
            err(404, "APPOINTMENT_NOT_FOUND", f"No appointment_id {appointment_id}")
        return {"appointments": [appt.__dict__]}

    # Handle phone or account_id lookup (existing logic)
    if phone:
        account = find_account_by_phone(phone)
        acct_id = account.account_id
    else:
        acct_id = account_id
        if acct_id not in ACCOUNTS:
            err(404, "ACCOUNT_NOT_FOUND", f"No account_id {acct_id}")

    items = [a for a in APPOINTMENTS.values() if a.account_id == acct_id]
    return {"appointments": [a.__dict__ for a in items]}

class CancelBody(BaseModel):
    reason: Optional[str] = None

@app.post("/appointments/{appointment_id}/cancel", response_model=Appointment)
async def cancel_appointment(appointment_id: str, body: Optional[CancelBody] = None):
    appt = APPOINTMENTS.get(appointment_id)
    if not appt:
        err(404, "APPOINTMENT_NOT_FOUND", f"No appointment_id {appointment_id}")
    if appt.status == "cancelled":
        err(409, "ALREADY_CANCELLED", "Appointment already cancelled")
    if appt.starts_at < datetime.utcnow():
        err(409, "IN_PAST", "Cannot cancel past appointments")

    appt.status = "cancelled"
    # (Optional) could log body.reason
    APPOINTMENTS[appointment_id] = appt
    return appt

# Optional: root route
@app.get("/")
async def root():
    return {"service": "barbershop", "version": "1.1.0"}