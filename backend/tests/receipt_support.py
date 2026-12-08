"""Signed-in users who upload receipts, shared by the receipt tests."""

from typing import Any

from fastapi.testclient import TestClient

from app.models import User
from tests.auth_support import bearer, sign_in
from tests.image_support import jpeg_bytes

URL = "/api/v1/receipts"


class Uploader:
    def __init__(self, client: TestClient, user: User) -> None:
        self.client = client
        self.user = user
        self.headers = bearer(sign_in(client, user)["access_token"])

    def upload(self, data: bytes, name: str = "receipt.jpg", **form: str) -> Any:
        return self.client.post(
            URL,
            headers=self.headers,
            files={"file": (name, data, "image/jpeg")},
            data=form,
        )

    def receipt(self, data: bytes | None = None, **form: str) -> dict[str, Any]:
        response = self.upload(data or jpeg_bytes(gps=True), **form)
        assert response.status_code == 202, response.text
        result: dict[str, Any] = response.json()
        return result

    def get(self, path: str = "") -> Any:
        return self.client.get(f"{URL}{path}", headers=self.headers)
