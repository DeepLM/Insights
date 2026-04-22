"""
Optional BCM (NVIDIA Base Command Manager) client.

Fetches real-time power, thermal, and GPU metrics from the BCM REST API.
Disabled by default — set DEEPLM_BCM_ENABLED=true and provide credentials
via environment variables to activate.
"""

import base64
import requests
import urllib3

from config import settings

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class BCMClient:
    def __init__(self):
        self.enabled = settings.BCM_ENABLED
        self._session = None

    def _get_session(self):
        if self._session is None:
            self._session = requests.Session()
            self._session.verify = False
            if settings.BCM_USERNAME and settings.BCM_PASSWORD:
                creds = f"{settings.BCM_USERNAME}:{settings.BCM_PASSWORD}"
                token = base64.b64encode(creds.encode()).decode()
                self._session.headers["Authorization"] = f"Basic {token}"
        return self._session

    def fetch_node_metrics(self, node: str) -> dict | None:
        """Fetch latest monitoring metrics for a node from BCM REST API."""
        if not self.enabled or not settings.BCM_HOST:
            return None
        try:
            session = self._get_session()
            url = f"{settings.BCM_HOST}/rest/v1/monitoring/latest/{node}"
            resp = session.get(url, timeout=5)
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                return {x.get("measurable", ""): x.get("raw") for x in items}
        except Exception:
            pass
        return None

    def fetch_all_nodes(self) -> dict[str, dict]:
        """Fetch metrics for all configured compute nodes."""
        result = {}
        for node in settings.COMPUTE_NODES:
            data = self.fetch_node_metrics(node)
            if data:
                result[node] = data
        return result
