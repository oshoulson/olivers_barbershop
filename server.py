from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Dict
from datetime import datetime, timedelta
import re

app = FastAPI(title="Barbershop Training API", version="1.0.0")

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
    account_id: str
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


def seed_data():
    # accounts
    acc1 = Account(account_id="ACCT-1001", name="Sam Booker", phone="+1 (415) 555-0101", rewards_balance=120, tier="Gold")
    acc2 = Account(account_id="ACCT-1002", name="Jamie Fade", phone="(212) 555-0199", rewards_balance=40)
    for acc in (acc1, acc2):
        ACCOUNTS[acc.account_id] = acc
        PHONE_INDEX[normalize_phone(acc.phone)] = acc.account_id

    # appointments (some in future, some past)
    now = datetime.utcnow()
    appt1 = Appointment(appointment_id="APPT-2001", account_id=acc1.account_id, barber="Ava", starts_at=now + timedelta(days=1, hours=2))
    appt2 = Appointment(appointment_id="APPT-2002", account_id=acc1.account_id, barber="Leo", starts_at=now - timedelta(days=3))  # past
    appt3 = Appointment(appointment_id="APPT-2003", account_id=acc2.account_id, barber="Maya", starts_at=now + timedelta(hours=5))
    for appt in (appt1, appt2, appt3):
        APPOINTMENTS[appt.appointment_id] = appt

seed_data()

# ---------- Helpers ----------

def err(status: int, code: str, message: str, details: Optional[dict] = None):
    raise HTTPException(status_code=status, detail={"error": ErrorPayload(code=code, message=message, details=details).dict()})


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
async def get_appointments(phone: Optional[str] = None, account_id: Optional[str] = None):
    if (phone and account_id) or (not phone and not account_id):
        err(400, "BAD_REQUEST", "Provide either 'phone' or 'account_id', not both")

    if phone:
        account = find_account_by_phone(phone)
        acct_id = account.account_id
    else:
        acct_id = account_id
        if acct_id not in ACCOUNTS:
            err(404, "ACCOUNT_NOT_FOUND", f"No account_id {acct_id}")

    items = [a.dict() for a in APPOINTMENTS.values() if a.account_id == acct_id]
    return {"appointments": items}


class CancelBody(BaseModel):
    reason: Optional[str] = None


@app.post("/appointments/{appointment_id}/cancel", response_model=Appointment)
async def cancel_appointment(appointment_id: str, body: CancelBody = None):
    appt = APPOINTMENTS.get(appointment_id)
    if not appt:
        err(404, "APPOINTMENT_NOT_FOUND", f"No appointment_id {appointment_id}")
    if appt.status == "cancelled":
        err(409, "ALREADY_CANCELLED", "Appointment already cancelled")
    if appt.starts_at < datetime.utcnow():
        err(409, "IN_PAST", "Cannot cancel past appointments")

    appt.status = "cancelled"
    # (We ignore reason but you could log it)
    APPOINTMENTS[appointment_id] = appt
    return appt

# Optional: root route
@app.get("/")
async def root():
    return {"service": "barbershop", "version": "1.0.0"}