from typing import TYPE_CHECKING, Any
from uuid import UUID

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client


class R2StorageService:
    def __init__(self, *, bucket_name: str, s3_client: "S3Client"):
        self.bucket_name = bucket_name
        self.s3_client = s3_client

    def generate_download_url(
        self,
        *,
        key: str,
        expires_in: int = 3600,
    ) -> str:
        return self.s3_client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": key,
            },
            ExpiresIn=expires_in,
        )

    def generate_upload_url(
        self,
        *,
        key: str,
        content_type: str,
        content_length: int,
        expires_in: int = 3600,
    ) -> str:
        # Content-Length is part of the signature, so the store rejects a body
        # whose size differs from the size the server approved.
        return self.s3_client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": key,
                "ContentType": content_type,
                "ContentLength": content_length,
                "IfNoneMatch": "*",
            },
            ExpiresIn=expires_in,
        )

    def head_object(self, *, key: str) -> dict[str, Any]:
        return dict(self.s3_client.head_object(Bucket=self.bucket_name, Key=key))

    def delete_object(self, *, key: str) -> None:
        self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)

    def generate_image_key(
        self,
        *,
        user_id: UUID,
        image_id: UUID,
        content_type: str,
    ) -> str:
        extensions = {
            "image/jpeg": "jpg",
            "image/png": "png",
            "image/webp": "webp",
        }
        return f"images/{user_id}/{image_id}.{extensions[content_type]}"

    def download_bytes(self, *, key: str, max_bytes: int) -> bytes:
        response = self.s3_client.get_object(
            Bucket=self.bucket_name,
            Key=key,
        )
        body = response["Body"]

        try:
            if response["ContentLength"] > max_bytes:
                raise ValueError("Image exceeds the size limit")

            data = body.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ValueError("Image exceeds the size limit")

            return data
        finally:
            body.close()
