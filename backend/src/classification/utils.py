from io import BytesIO

from botocore.exceptions import (
    BotoCoreError,
    ClientError,
    ConnectionClosedError,
    ConnectTimeoutError,
    EndpointConnectionError,
    ReadTimeoutError,
)
from PIL import Image as PILImage
from PIL import ImageOps, UnidentifiedImageError

from src.classification.exceptions import ImageDownloadError, InvalidImageError
from src.images.constants import MAX_IMAGE_PIXELS, MAX_IMAGE_SIZE_BYTES
from src.storage.service import R2StorageService


def open_image(
    *,
    storage: R2StorageService,
    key: str,
    expected_content_type: str | None = None,
) -> PILImage.Image:
    try:
        data = storage.download_bytes(key=key, max_bytes=MAX_IMAGE_SIZE_BYTES)
    except ValueError as exc:
        raise InvalidImageError("Image exceeds the upload size limit") from exc
    except ClientError as exc:
        error = exc.response.get("Error", {})
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)
        retryable = (
            status == 429
            or status >= 500
            or error.get("Code")
            in {
                "SlowDown",
                "Throttling",
                "RequestTimeout",
                "InternalError",
                "ServiceUnavailable",
            }
        )
        raise ImageDownloadError(
            "R2 could not serve the image",
            retryable=retryable,
            object_missing=error.get("Code") in {"NoSuchKey", "NotFound", "404"},
        ) from exc
    except (
        ConnectionClosedError,
        ConnectTimeoutError,
        EndpointConnectionError,
        ReadTimeoutError,
    ) as exc:
        raise ImageDownloadError("R2 connection failed", retryable=True) from exc
    except BotoCoreError as exc:
        raise ImageDownloadError("R2 download failed") from exc

    try:
        with BytesIO(data) as buffer, PILImage.open(buffer) as source:
            content_types = {
                "JPEG": "image/jpeg",
                # Phone and camera JPEGs that embed a second image (often a depth
                # map or preview). The first frame is the photo itself.
                "MPO": "image/jpeg",
                "PNG": "image/png",
                "WEBP": "image/webp",
            }
            actual_type = content_types.get(source.format or "")
            if actual_type is None or (
                expected_content_type is not None
                and actual_type != expected_content_type
            ):
                raise InvalidImageError("Image format does not match its declared type")
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise InvalidImageError("Image exceeds the decoded pixel limit")
            if source.format != "MPO" and getattr(source, "n_frames", 1) != 1:
                raise InvalidImageError("Animated images are not supported")
            source.seek(0)
            source.load()
            oriented = ImageOps.exif_transpose(source)
            try:
                return oriented.convert("RGBA")
            finally:
                oriented.close()
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        PILImage.DecompressionBombError,
    ) as exc:
        raise InvalidImageError("Image could not be decoded") from exc


def composite_cutout_on_white(
    *,
    image: PILImage.Image,
) -> PILImage.Image:
    from rembg import remove

    result = remove(image)

    if not isinstance(result, PILImage.Image):
        raise TypeError("Expected rembg to return a Pillow image")

    result = result.convert("RGBA")
    background = PILImage.new("RGBA", result.size, "white")

    return PILImage.alpha_composite(background, result).convert("RGB")
