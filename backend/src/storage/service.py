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
        expires_in: int = 3600,
    ) -> str:
        return self.s3_client.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_in,
        )

    def generate_staging_key(
        self,
        *,
        user_id: UUID,
        image_id: UUID,
    ) -> str:
        return f"staging/{user_id}/{image_id}"

    def head_object(self, *, key: str) -> dict[str, Any]:
        return dict(self.s3_client.head_object(Bucket=self.bucket_name, Key=key))

    def delete_object(self, *, key: str) -> None:
        self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)

    def generate_image_key(
        self,
        *,
        user_id: UUID,
        image_id: UUID,
    ) -> str:
        return f"images/{user_id}/{image_id}.webp"
