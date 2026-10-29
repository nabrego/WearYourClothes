from typing import TYPE_CHECKING, cast

import boto3
from botocore.config import Config

from src.storage.config import storage_settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

s3 = cast(
    "S3Client",
    boto3.client(
        service_name="s3",
        endpoint_url=storage_settings.r2_endpoint_url,
        aws_access_key_id=storage_settings.r2_access_key_id,
        aws_secret_access_key=storage_settings.r2_secret_access_key.get_secret_value(),
        region_name="auto",
        config=Config(signature_version="s3v4"),
    ),
)
