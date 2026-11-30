"""
AEGIS-Traffic — Centralized API Client (AegisClient)
Provides standard HTTP operations, auth header management, retry strategies, and structured logging.
"""

import os
from typing import Any, Dict, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from dashboard.services.logger import logger


class AegisAPIError(Exception):
    """Custom exception raised for Aegis API operational failures."""

    def __init__(
        self, message: str, status_code: Optional[int] = None, detail: Any = None
    ):
        if detail:
            if isinstance(detail, dict):
                err_msg = detail.get("detail", detail.get("error", str(detail)))
            elif isinstance(detail, list):
                err_msg = (
                    detail[0].get("msg", str(detail[0])) if detail else str(detail)
                )
            else:
                err_msg = str(detail)
            formatted = f"{message}: {err_msg}"
        else:
            formatted = message
        super().__init__(formatted)
        self.message = formatted
        self.status_code = status_code
        self.detail = detail


class AegisClient:
    """Centralized HTTP Client for backend communication."""

    def __init__(self, base_url: Optional[str] = None, timeout: int = 8):
        self.base_url = (
            base_url or os.environ.get("AEGIS_BACKEND_URL", "http://127.0.0.1:8000")
        ).rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()

        # Configure connection pooling and retries
        retries = Retry(
            total=3,
            backoff_factor=0.3,
            status_forcelist=[500, 502, 503, 504],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retries)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    def _get_headers(self, token: Optional[str] = None) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def is_alive(self) -> bool:
        """Checks if backend service is reachable."""
        try:
            r = self.session.get(f"{self.base_url}/", timeout=2)
            return r.status_code == 200
        except requests.RequestException:
            return False

    def login(self, username: str, password: str) -> Dict[str, Any]:
        """Authenticates user against FastAPI auth module."""
        url = f"{self.base_url}/api/v1/auth/login"
        try:
            logger.info(f"Authenticating user: {username}")
            res = self.session.post(
                url,
                json={"username": username, "password": password},
                timeout=self.timeout,
            )
            if res.status_code == 200:
                logger.info(f"Authentication successful for {username}")
                return res.json()

            try:
                detail = res.json().get("detail", "Authentication failed.")
            except Exception:
                detail = res.text or "Access denied."
            logger.warning(f"Login failed for {username}: {detail}")
            raise AegisAPIError(
                "Authentication Error", status_code=res.status_code, detail=detail
            )
        except requests.RequestException as e:
            logger.exception(f"Connection error during login for {username}: {e}")
            raise AegisAPIError(
                "Backend microservice offline on port 8000. Please start the FastAPI server first.",
                detail=str(e),
            )

    def register(self, username: str, password: str, role: str) -> Dict[str, Any]:
        """Registers new operator credentials."""
        url = f"{self.base_url}/api/v1/auth/register"
        try:
            logger.info(f"Registering new user: {username} with role: {role}")
            res = self.session.post(
                url,
                json={"username": username, "password": password, "role": role},
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
            try:
                detail = res.json().get("detail", "Registration failed.")
            except Exception:
                detail = res.text or "Registration failed."
            raise AegisAPIError(
                "Registration Error", status_code=res.status_code, detail=detail
            )
        except requests.RequestException as e:
            logger.exception(
                f"Connection error during registration for {username}: {e}"
            )
            raise AegisAPIError(
                "Backend microservice offline on port 8000.", detail=str(e)
            )

    def get_dashboard_summary(self, token: str) -> Dict[str, Any]:
        """Fetches live dashboard summary stats."""
        url = f"{self.base_url}/api/v1/dashboard/summary"
        try:
            res = self.session.get(
                url, headers=self._get_headers(token), timeout=self.timeout
            )
            if res.status_code == 200:
                return res.json()
            return {}
        except requests.RequestException as e:
            logger.error(f"Failed to fetch dashboard summary: {e}")
            return {}

    def get_history(self, token: str) -> Dict[str, Any]:
        """Fetches historical traffic flow data."""
        url = f"{self.base_url}/api/v1/history"
        try:
            res = self.session.get(
                url, headers=self._get_headers(token), timeout=self.timeout
            )
            if res.status_code == 200:
                return res.json()
            return {}
        except requests.RequestException as e:
            logger.error(f"Failed to fetch traffic history: {e}")
            return {}

    def chat_copilot(self, query: str, token: str) -> Dict[str, Any]:
        """Sends operational prompt to AI Copilot engine."""
        url = f"{self.base_url}/api/v1/chat"
        try:
            payload = {
                "user_message": query,
                "incident_context": "None",
                "session_token": token,
            }
            res = self.session.post(
                url, json=payload, headers=self._get_headers(token), timeout=12
            )
            if res.status_code == 200:
                return res.json()
            return {
                "reply": f"Unable to connect to AI Copilot inference backend. ERROR {res.status_code}: {res.text}"
            }
        except requests.RequestException as e:
            logger.error(f"Copilot API error: {e}")
            return {"reply": f"Copilot service unavailable. {e}"}

    def get_violations(self, token: str) -> Dict[str, Any]:
        """Fetches traffic violations ledger."""
        url = f"{self.base_url}/api/v1/violations"
        try:
            res = self.session.get(
                url, headers=self._get_headers(token), timeout=self.timeout
            )
            if res.status_code == 200:
                return res.json()
            return {}
        except requests.RequestException as e:
            logger.error(f"Failed to fetch violations: {e}")
            return {}

    def get_anpr(self, token: str) -> Dict[str, Any]:
        """Fetches ANPR detection records."""
        url = f"{self.base_url}/api/v1/anpr"
        try:
            res = self.session.get(
                url, headers=self._get_headers(token), timeout=self.timeout
            )
            if res.status_code == 200:
                return res.json()
            return {}
        except requests.RequestException as e:
            logger.error(f"Failed to fetch ANPR records: {e}")
            return {}

    def get(self, endpoint: str, token: Optional[str] = None) -> Any:
        url = self.base_url + "/" + endpoint.lstrip("/")
        try:
            return self.session.get(
                url, headers=self._get_headers(token), timeout=self.timeout
            )
        except requests.RequestException as e:
            logger.error(f"GET request to {endpoint} failed: {e}")
            raise AegisAPIError(f"GET request failed: {e}", detail=str(e))

    def get_impact_ledger(self, token: Optional[str] = None) -> Dict[str, Any]:
        try:
            url = self.base_url + "/api/v1/oversight/ledger"
            res = self.session.get(
                url, headers=self._get_headers(token), timeout=self.timeout
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass

        try:
            from app.db.database import SessionLocal
            from app.services.impact.ledger import ImpactLedgerService

            db = SessionLocal()
            try:
                return ImpactLedgerService.calculate_ledger(db)
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Local ledger calculation failed: {e}")
            return {}

    def execute_scan(
        self,
        scenario: str,
        operational_mode: str = "AI Automated Fusion",
        location_name: str = "New Delhi",
        lat: float = 28.63,
        lon: float = 77.21,
        token: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            from app.worker import analyze_traffic_task

            payload = {
                "scenario": scenario,
                "operational_mode": operational_mode,
                "location_name": location_name,
                "latitude": lat,
                "longitude": lon,
                "model_tier": "yolo",
            }
            user_context = {"username": "Operator", "user_id": 1}
            return analyze_traffic_task.run(payload, user_context)
        except Exception as e:
            logger.error(f"Failed to execute scan: {e}")
            return {}
