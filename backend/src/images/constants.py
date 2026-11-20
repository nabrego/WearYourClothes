from enum import Enum

MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
UPLOAD_URL_TTL_SECONDS = 600
DOWNLOAD_URL_TTL_SECONDS = 900
# Upper bound on image ids per batched download-URL request.
MAX_URL_BATCH_SIZE = 100
# Upper bound on one user's images that are uploading or waiting for the shared
# worker, so one account cannot monopolize the processing queue.
MAX_UNFINISHED_IMAGES_PER_USER = 10


class ImageContentType(str, Enum):
    JPEG = "image/jpeg"
    PNG = "image/png"
    WEBP = "image/webp"


class ImageStatus(str, Enum):
    PENDING = "pending"
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"
    DELETING = "deleting"


class ClassificationStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
