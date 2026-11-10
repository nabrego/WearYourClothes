import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from src.auth.dependencies import get_current_user
from src.outfits.dependencies import get_outfits_service
from src.outfits.router import outfits_router
from src.outfits.service import OutfitsService

app = FastAPI()
app.include_router(
    outfits_router,
    prefix="/api/v1/outfits",
    dependencies=[Depends(get_current_user)],
)


class OutfitRouterTests(unittest.TestCase):
    def setUp(self):
        self.service = AsyncMock(spec=OutfitsService)
        self.outfit = {
            "id": 1,
            "is_favorite": False,
            "clothing_items": [],
            "calendar_entries": [],
        }
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id=uuid.uuid4()
        )
        app.dependency_overrides[get_outfits_service] = lambda: self.service
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()

    def test_collection_returns_a_list(self):
        self.service.get_outfits.return_value = [self.outfit]
        response = self.client.get("/api/v1/outfits/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [self.outfit])

    def test_detail_returns_one_outfit(self):
        self.service.get_outfit.return_value = self.outfit
        response = self.client.get("/api/v1/outfits/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), self.outfit)
