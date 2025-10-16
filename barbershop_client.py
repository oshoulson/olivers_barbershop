import os
import requests
from typing import Optional, Dict, Any, List

BASE_URL = os.getenv("BARBERSHOP_API_BASE", "https://olivers-barbershop.onrender.com/")

class BarbershopAPI:
    def __init__(self, base_url: Optional[str] = None, timeout: int = 10):
        self.base_url = base_url or BASE_URL
        self.timeout = timeout

    # ---- Endpoint wrappers ----
    def get_account(self, phone: str) -> Dict[str, Any]:
        r = requests.get(f"{self.base_url}/account", params={"phone": phone}, timeout=self.timeout)
        self._raise_for_error(r)
        return r.json()

    def get_appointments(self, *, phone: Optional[str] = None, account_id: Optional[str] = None, appointment_id: Optional[str] = None) -> List[Dict[str, Any]]:
        # Count how many parameters are provided
        provided_params = sum([bool(phone), bool(account_id), bool(appointment_id)])
        
        if provided_params == 0:
            raise ValueError("Provide either phone, account_id, or appointment_id")
        elif provided_params > 1:
            raise ValueError("Provide only one of: phone, account_id, or appointment_id")
        
        r = requests.get(f"{self.base_url}/appointments", params={"phone": phone, "account_id": account_id, "appointment_id": appointment_id}, timeout=self.timeout)
        self._raise_for_error(r)
        return r.json().get("appointments", [])

    def cancel_appointment(self, appointment_id: str, reason: Optional[str] = None) -> Dict[str, Any]:
        r = requests.post(f"{self.base_url}/appointments/{appointment_id}/cancel", json={"reason": reason} if reason else None, timeout=self.timeout)
        self._raise_for_error(r)
        return r.json()

    # ---- Helpers ----
    def _raise_for_error(self, resp: requests.Response):
        if resp.status_code >= 400:
            try:
                payload = resp.json()
            except Exception:
                resp.raise_for_status()
            # Handle FastAPI error format: {"detail": {"error": {...}}}
            err = payload.get("detail", {}).get("error") or payload.get("error") or {}
            code = err.get("code", "HTTP_ERROR")
            message = err.get("message", f"HTTP {resp.status_code}")
            details = err.get("details")
            raise APIError(code, message, details, status=resp.status_code)

class APIError(Exception):
    def __init__(self, code: str, message: str, details: Optional[dict] = None, status: Optional[int] = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = details
        self.status = status