import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from src.auth.dependencies import (
    get_current_session,
    get_current_user,
    require_csrf_for_unsafe_methods,
)
from src.config import settings
from src.images.dependencies import get_images_service
from src.images.exceptions import (
    ImageCreateError,
    ImageDeleteError,
    ImageNotFound,
    ImageStorageUnavailable,
    ImageUpdateError,
)
from src.images.router import images_router
from src.images.service import ImageService


class ImageRouterTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(
            images_router,
            prefix="/api/v1/images",
            dependencies=[
                Depends(get_current_user),
                Depends(require_csrf_for_unsafe_methods),
            ],
        )
        self.user_id = uuid.uuid4()
        self.image_id = uuid.uuid4()
        self.service = AsyncMock(spec=ImageService)
        self.app.dependency_overrides[get_current_user] = lambda: SimpleNamespace(
            id=self.user_id
        )
        self.app.dependency_overrides[get_current_session] = lambda: SimpleNamespace(
            csrf_token="test-csrf"
        )
        self.app.dependency_overrides[get_images_service] = lambda: self.service
        self.client = TestClient(self.app)
        self.headers = {"origin": settings.frontend_origin, "X-CSRF-Token": "test-csrf"}
        self.base = "/api/v1/images"
        self.path = f"{self.base}/{self.image_id}"
        self.payload = {
            "original_filename": "shirt.jpg",
            "content_type": "image/jpeg",
            "size_bytes": 100,
        }
        self.result = self.payload | {
            "id": str(self.image_id),
            "status": "pending",
            "classification_status": "pending",
            "expires_at": "2026-10-28T12:10:00Z",
            "created_at": "2026-10-28T12:00:00Z",
            "updated_at": "2026-10-28T12:00:00Z",
        }

    def tearDown(self):
        self.client.close()

    def test_routes_forward_authenticated_owner_and_serialize_responses(self):
        self.service.get_images.return_value = [self.result]
        self.service.get_image.return_value = self.result
        self.service.update_image.return_value = self.result
        self.service.complete_upload.return_value = self.result | {"status": "uploaded"}
        self.service.create_image.return_value = {
            "image": self.result,
            "upload_url": "https://example.com/put",
            "expires_at": self.result["expires_at"],
            "headers": {"Content-Type": "image/jpeg", "If-None-Match": "*"},
        }
        self.service.get_download_url.return_value = {
            "url": "https://example.com/get",
            "expires_at": self.result["expires_at"],
        }
        self.assertEqual(self.client.get(f"{self.base}/").status_code, 200)
        self.service.get_images.assert_awaited_once_with(user_id=self.user_id)
        self.assertEqual(self.client.get(self.path).json()["id"], str(self.image_id))
        self.service.get_image.assert_awaited_once_with(
            image_id=self.image_id, user_id=self.user_id
        )
        response = self.client.post(
            f"{self.base}/uploads", json=self.payload, headers=self.headers
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json()["headers"],
            {"Content-Type": "image/jpeg", "If-None-Match": "*"},
        )
        self.assertEqual(
            self.service.create_image.call_args.kwargs["user_id"], self.user_id
        )
        response = self.client.post(f"{self.path}/complete", headers=self.headers)
        self.assertEqual(response.json()["status"], "uploaded")
        self.service.complete_upload.assert_awaited_once_with(
            image_id=self.image_id, user_id=self.user_id
        )
        self.assertEqual(self.client.get(f"{self.path}/url").status_code, 200)
        self.service.get_download_url.assert_awaited_once_with(
            image_id=self.image_id, user_id=self.user_id
        )
        response = self.client.patch(
            self.path, json={"original_filename": "renamed.jpg"}, headers=self.headers
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.service.update_image.call_args.kwargs["user_id"], self.user_id
        )
        response = self.client.delete(self.path, headers=self.headers)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.service.delete_image.assert_awaited_once_with(
            image_id=self.image_id, user_id=self.user_id
        )

    def test_batch_urls_route_dedupes_ids_and_bounds_batch_size(self):
        other_id = uuid.uuid4()
        self.service.get_download_urls.return_value = {
            self.image_id: {
                "url": "https://example.com/get",
                "expires_at": "2026-10-28T12:15:00Z",
            }
        }
        response = self.client.get(
            f"{self.base}/urls",
            params=[
                ("ids", str(self.image_id)),
                ("ids", str(other_id)),
                ("ids", str(self.image_id)),
            ],
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["urls"][str(self.image_id)]["url"],
            "https://example.com/get",
        )
        self.service.get_download_urls.assert_awaited_once_with(
            image_ids=[self.image_id, other_id], user_id=self.user_id
        )
        self.assertEqual(self.client.get(f"{self.base}/urls").status_code, 422)
        too_many = [("ids", str(uuid.uuid4())) for _ in range(101)]
        self.assertEqual(
            self.client.get(f"{self.base}/urls", params=too_many).status_code, 422
        )

    def test_service_errors_become_public_errors(self):
        for method, path, payload, service_method, error, expected in (
            (
                "post",
                f"{self.base}/uploads",
                self.payload,
                "create_image",
                ImageCreateError(),
                500,
            ),
            (
                "post",
                f"{self.path}/complete",
                None,
                "complete_upload",
                ImageUpdateError(),
                500,
            ),
            ("patch", self.path, {}, "update_image", ImageUpdateError(), 500),
            ("delete", self.path, None, "delete_image", ImageDeleteError(), 500),
            ("get", self.path, None, "get_image", ImageNotFound(), 404),
            (
                "get",
                f"{self.path}/url",
                None,
                "get_download_url",
                ImageStorageUnavailable(),
                503,
            ),
        ):
            with self.subTest(error=type(error).__name__):
                getattr(self.service, service_method).side_effect = error
                response = self.client.request(
                    method, path, json=payload, headers=self.headers
                )
                self.assertEqual(response.status_code, expected)
                self.assertIn("detail", response.json())

    def test_writes_require_csrf_and_trusted_origin(self):
        for headers in (
            {},
            {"origin": "https://untrusted.example", "X-CSRF-Token": "test-csrf"},
        ):
            response = self.client.post(
                f"{self.base}/uploads", json=self.payload, headers=headers
            )
            self.assertEqual(response.status_code, 403)
        self.service.create_image.assert_not_awaited()

    def test_reads_require_authentication(self):
        self.app.dependency_overrides.pop(get_current_user)
        self.app.dependency_overrides.pop(get_current_session)
        self.assertEqual(self.client.get(f"{self.base}/").status_code, 401)
        self.service.get_images.assert_not_awaited()

    def test_client_cannot_set_processing_status_or_storage_key(self):
        for payload in ({"status": "ready"}, {"object_key": "other/key"}):
            response = self.client.patch(self.path, json=payload, headers=self.headers)
            self.assertEqual(response.status_code, 422)
        self.service.update_image.assert_not_awaited()
