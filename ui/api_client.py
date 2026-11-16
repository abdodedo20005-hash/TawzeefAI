"""Tiny shared HTTP client for every Streamlit page. Pages call the API only; they never touch the database."""
import os

import requests

API_URL = os.environ.get("API_URL", "http://localhost:8000")


class APIError(Exception):
    def __init__(self, status: int, detail):
        self.status, self.detail = status, detail  # detail is a string, or a dict like {"code": ..., "message": ...}
        super().__init__(f"{status}: {detail}")


class APIClient:
    def __init__(self, token: str | None = None):
        self.token = token

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    def _handle(self, r: requests.Response):
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            raise APIError(r.status_code, detail)
        return r.json()

    def login(self, email: str, password: str) -> dict:
        r = requests.post(f"{API_URL}/auth/login", data={"username": email, "password": password}, timeout=30)
        data = self._handle(r)
        self.token = data["access_token"]
        return data

    def get(self, path: str, **params):
        return self._handle(requests.get(f"{API_URL}{path}", headers=self._headers(), params=params, timeout=60))

    def post(self, path: str, json=None, files=None, data=None):
        return self._handle(requests.post(f"{API_URL}{path}", headers=self._headers(), json=json, files=files,
                                          data=data, timeout=120))
