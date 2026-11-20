"""Inspect actual SDK signatures without sending requests to R2."""

import unittest
from urllib.parse import parse_qs, urlparse

import boto3
from botocore.config import Config

from src.storage.service import R2StorageService


class StorageUploadTests(unittest.TestCase):
    def test_create_only_condition_is_required_by_presigned_signature(self):
        client = boto3.client(
            "s3",
            endpoint_url="https://example.r2.cloudflarestorage.com",
            aws_access_key_id="test-access-key",
            aws_secret_access_key="test-secret-key",
            region_name="auto",
            config=Config(signature_version="s3v4"),
        )
        try:
            storage = R2StorageService(bucket_name="test-bucket", s3_client=client)
            url = storage.generate_upload_url(
                key="images/user/image.jpg",
                content_type="image/jpeg",
                content_length=1234,
                expires_in=600,
            )
            query = parse_qs(urlparse(url).query)
            signed_headers = query["X-Amz-SignedHeaders"][0].split(";")
            self.assertIn("if-none-match", signed_headers)
            self.assertIn("content-type", signed_headers)
            # The approved size is signed, so a larger body is rejected by the store.
            self.assertIn("content-length", signed_headers)
            self.assertEqual(query["X-Amz-Expires"], ["600"])
            self.assertEqual(urlparse(url).path, "/test-bucket/images/user/image.jpg")
            # Changing the required value changes the signature, so a caller
            # cannot remove the create-only condition while retaining authorization.
            other_url = client.generate_presigned_url(
                "put_object",
                Params={
                    "Bucket": "test-bucket",
                    "Key": "images/user/image.jpg",
                    "ContentType": "image/jpeg",
                    "IfNoneMatch": '"different-etag"',
                },
                ExpiresIn=600,
            )
            other_query = parse_qs(urlparse(other_url).query)
            self.assertNotEqual(
                query["X-Amz-Signature"], other_query["X-Amz-Signature"]
            )
        finally:
            client.close()
