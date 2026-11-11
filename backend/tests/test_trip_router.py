import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from src.ai.utils.state import PackingState
from src.auth.dependencies import (
    get_current_session,
    get_current_user,
    require_csrf_for_unsafe_methods,
)
from src.config import settings
from src.database import get_db
from src.trips.dependencies import get_trips_service
from src.trips.exceptions import (
    InvalidTripDates,
    PackingRecommendationNotFound,
    PackingRecommendationSaveError,
    TripConflict,
    TripCreateError,
    TripDeleteError,
    TripNotFound,
    TripUpdateError,
)
from src.trips.router import trips_router
from src.trips.service import TripsService

app = FastAPI()
app.include_router(
    trips_router,
    prefix="/api/v1/trips",
    dependencies=[Depends(get_current_user), Depends(require_csrf_for_unsafe_methods)],
)


class TripRouterTests(unittest.TestCase):
    def setUp(self):
        self.user_id = uuid.uuid4()
        self.service = AsyncMock(spec=TripsService)
        self.original_overrides = app.dependency_overrides.copy()
        app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id=self.user_id
        )
        app.dependency_overrides[get_current_session] = lambda: SimpleNamespace(
            csrf_token="test-csrf"
        )
        app.dependency_overrides[get_trips_service] = lambda: self.service
        self.client = TestClient(app)
        self.headers = {"origin": settings.frontend_origin, "X-CSRF-Token": "test-csrf"}
        self.payload = {
            "name": "Weekend",
            "destination_name": "Seattle",
            "latitude": "47.606200",
            "longitude": "-122.332100",
            "timezone": "America/Los_Angeles",
            "arrival_date": "2026-11-06",
            "departure_date": "2026-11-08",
        }
        self.result = self.payload | {
            "id": 1,
            "duration_days": 3,
            "created_at": "2026-10-18T00:00:00Z",
            "updated_at": "2026-10-18T00:00:00Z",
            "bags": [],
            "events": [],
        }

    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(self.original_overrides)

    def test_crud_status_codes_and_owner_forwarding(self):
        self.service.get_trips.return_value = [self.result]
        self.service.get_trip.return_value = self.result
        self.service.create_trip.return_value = self.result
        self.service.update_trip.return_value = self.result
        self.assertEqual(self.client.get("/api/v1/trips/").json()[0]["id"], 1)
        self.service.get_trips.assert_awaited_once_with(user_id=self.user_id)
        self.assertEqual(self.client.get("/api/v1/trips/1").status_code, 200)
        self.service.get_trip.assert_awaited_once_with(trip_id=1, user_id=self.user_id)
        response = self.client.post(
            "/api/v1/trips/", json=self.payload, headers=self.headers
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["duration_days"], 3)
        self.assertEqual(
            self.service.create_trip.call_args.kwargs["user_id"], self.user_id
        )
        self.assertEqual(
            self.client.patch(
                "/api/v1/trips/1", json={"notes": None}, headers=self.headers
            ).status_code,
            200,
        )
        kwargs = self.service.update_trip.call_args.kwargs
        self.assertEqual(kwargs["user_id"], self.user_id)
        self.assertEqual(kwargs["data"].model_dump(exclude_unset=True), {"notes": None})
        response = self.client.delete("/api/v1/trips/1", headers=self.headers)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.service.delete_trip.assert_awaited_once_with(
            trip_id=1, user_id=self.user_id
        )

    def test_service_errors_become_public_errors(self):
        for method, path, body, service_method, error, expected in (
            (
                "post",
                "/api/v1/trips/",
                self.payload,
                "create_trip",
                TripCreateError(),
                500,
            ),
            ("patch", "/api/v1/trips/1", {}, "update_trip", TripUpdateError(), 500),
            ("delete", "/api/v1/trips/1", None, "delete_trip", TripDeleteError(), 500),
            ("get", "/api/v1/trips/1", None, "get_trip", TripNotFound(), 404),
            (
                "post",
                "/api/v1/trips/",
                self.payload,
                "create_trip",
                TripConflict(),
                409,
            ),
            ("patch", "/api/v1/trips/1", {}, "update_trip", InvalidTripDates(), 422),
        ):
            with self.subTest(error=type(error).__name__):
                getattr(self.service, service_method).side_effect = error
                response = self.client.request(
                    method, path, json=body, headers=self.headers
                )
                self.assertEqual(response.status_code, expected)
                self.assertIn("detail", response.json())

    def test_csrf_is_required_for_writes(self):
        response = self.client.post("/api/v1/trips/", json=self.payload)
        self.assertEqual(response.status_code, 403)
        self.service.create_trip.assert_not_awaited()

    def test_packing_recommendation_returns_only_public_fields(self):
        state = PackingState(
            trip_id=1,
            status="needs_input",
            missing_inputs=["bags"],
            repair_attempts=2,
        )
        app.dependency_overrides[get_db] = lambda: "session"
        self.service.save_packing_recommendation.side_effect = lambda *, data, **_: (
            data.model_copy(update={"created_at": "2026-11-10T00:00:00Z"})
        )
        with patch(
            "src.trips.router.run_packing_agent", AsyncMock(return_value=state)
        ) as run:
            response = self.client.post(
                "/api/v1/trips/1/packing-recommendation", headers=self.headers
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "created_at": "2026-11-10T00:00:00Z",
                "status": "needs_input",
                "missing_inputs": ["bags"],
                "warnings": [],
                "result": None,
            },
        )
        self.assertEqual(run.await_args.args, (1,))
        context = run.await_args.kwargs["context"]
        self.assertEqual(context.user_id, self.user_id)
        self.assertEqual(context.session, "session")
        saved = self.service.save_packing_recommendation.call_args.kwargs
        self.assertEqual(saved["trip_id"], 1)
        self.assertEqual(saved["user_id"], self.user_id)
        self.assertEqual(saved["data"].status, "needs_input")

    def test_packing_recommendation_save_failure_is_reported(self):
        app.dependency_overrides[get_db] = lambda: "session"
        self.service.save_packing_recommendation.side_effect = (
            PackingRecommendationSaveError()
        )
        state = PackingState(trip_id=1, status="complete")
        with patch("src.trips.router.run_packing_agent", AsyncMock(return_value=state)):
            response = self.client.post(
                "/api/v1/trips/1/packing-recommendation", headers=self.headers
            )
        self.assertEqual(response.status_code, 500)

    def test_latest_packing_recommendation_is_returned(self):
        self.service.get_latest_packing_recommendation.return_value = {
            "created_at": "2026-11-10T00:00:00Z",
            "status": "complete",
            "missing_inputs": [],
            "warnings": ["Check the weather."],
            "result": None,
        }
        response = self.client.get("/api/v1/trips/1/packing-recommendation")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["warnings"], ["Check the weather."])
        self.service.get_latest_packing_recommendation.assert_awaited_once_with(
            trip_id=1, user_id=self.user_id
        )
        self.service.get_latest_packing_recommendation.side_effect = (
            PackingRecommendationNotFound()
        )
        response = self.client.get("/api/v1/trips/1/packing-recommendation")
        self.assertEqual(response.status_code, 404)

    def test_packing_recommendation_rejects_invalid_trip_id(self):
        with patch("src.trips.router.run_packing_agent", AsyncMock()) as run:
            response = self.client.post(
                "/api/v1/trips/0/packing-recommendation", headers=self.headers
            )
        self.assertEqual(response.status_code, 422)
        run.assert_not_awaited()

    def test_authentication_is_required(self):
        app.dependency_overrides.pop(get_current_user)
        app.dependency_overrides.pop(get_current_session)
        self.assertEqual(self.client.get("/api/v1/trips/").status_code, 401)
        self.service.get_trips.assert_not_awaited()

    def test_invalid_request_is_rejected_before_service(self):
        response = self.client.post("/api/v1/trips/", json={}, headers=self.headers)
        self.assertEqual(response.status_code, 422)
        self.service.create_trip.assert_not_awaited()
