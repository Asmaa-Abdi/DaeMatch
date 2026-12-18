from typing import Any, cast

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Connection

User = get_user_model()


class ConnectionApiTests(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        user_model = cast(Any, User)
        self.sender = user_model.objects.create_user(
            username="talent",
            email="talent@example.com",
            password="StrongPass!834",
            role=user_model.Role.DEVELOPER,
            location="Mogadishu",
        )
        self.receiver = user_model.objects.create_user(
            username="employer",
            email="employer@example.com",
            password="StrongPass!834",
            role=user_model.Role.EMPLOYER,
            location="Nairobi",
        )

    def test_connection_request_and_receiver_acceptance(self):
        api: Any = self.api_client
        self.api_client.force_authenticate(user=self.sender)
        created = api.post("/api/network/connections/", {"receiver_id": self.receiver.pk}, format="json")
        self.assertEqual(created.status_code, 201)
        connection_id = created.data["id"]
        self.assertEqual(created.data["status"], "pending")

        self.api_client.force_authenticate(user=self.receiver)
        denied = api.post(f"/api/network/connections/{connection_id}/accept/", {}, format="json")
        self.assertEqual(denied.status_code, 200)
        self.assertEqual(denied.data["status"], "accepted")
        self.assertEqual(Connection.objects.get(pk=connection_id).status, Connection.Status.ACCEPTED)
        self.assertEqual(api.get("/api/network/connections/").data[0]["sender"]["username"], "talent")