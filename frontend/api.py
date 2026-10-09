"""HTTP client for the JalMitra FastAPI backend."""
import logging

import requests

BASE_URL = "http://127.0.0.1:8000"
logger = logging.getLogger(__name__)
SESSION = requests.Session()
SESSION.headers.update({"Accept": "application/json"})


class BackendError(RuntimeError):
    """Readable backend connection / validation error."""


def _request(method: str, path: str, payload=None, timeout=25):
    try:
        response = SESSION.request(method, f"{BASE_URL}{path}", json=payload, timeout=timeout)
        if not response.ok:
            detail = response.text[:700]
            try:
                body = response.json()
                detail = str(body.get("detail", body))[:700] if isinstance(body, dict) else str(body)[:700]
            except ValueError:
                pass
            logger.warning("Backend %s %s returned %s: %s", method, path, response.status_code, detail)
            raise BackendError(f"Backend returned {response.status_code}: {detail}")
        try:
            return response.json()
        except ValueError as exc:
            logger.warning("Backend %s %s returned invalid JSON", method, path)
            raise BackendError("The backend returned an unreadable response. Try again.") from exc
    except requests.ConnectionError as exc:
        logger.warning("Could not connect to backend at %s%s", BASE_URL, path)
        raise BackendError("Cannot connect to FastAPI at 127.0.0.1:8000. Start the backend in a separate terminal.") from exc
    except requests.Timeout as exc:
        logger.warning("Backend request timed out: %s%s", BASE_URL, path)
        raise BackendError("The backend took too long to respond. Try again.") from exc


def health():
    try:
        return _request("GET", "/openapi.json", timeout=5)
    except BackendError:
        return None


def options():
    return _request("GET", "/options", timeout=8)


def recommend(farm: dict, pump: dict, supply: dict | None = None, language: str = "en") -> dict:
    body = {"farm": farm, "pump": pump, "language": language}
    if supply:
        body["supply"] = supply
    return _request("POST", "/recommend", body)


def impact(farm: dict, pump: dict, supply: dict | None = None, language: str = "en") -> dict:
    body = {"farm": farm, "pump": pump, "language": language}
    if supply:
        body["supply"] = supply
    return _request("POST", "/impact", body)


def simulate(**kwargs) -> dict:
    return _request("POST", "/simulate", kwargs)
