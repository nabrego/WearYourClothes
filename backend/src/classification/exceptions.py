class ImageProcessingError(Exception):
    """A processing failure that a worker can inspect before retrying."""

    retryable = False


class InvalidImageError(ImageProcessingError):
    """The original upload is invalid or exceeds image limits."""


class ImageDownloadError(ImageProcessingError):
    """The original object could not be downloaded."""

    def __init__(
        self, message: str, *, retryable: bool = False, object_missing: bool = False
    ):
        super().__init__(message)
        self.retryable = retryable
        self.object_missing = object_missing


class ImageClassificationError(ImageProcessingError):
    """Background removal, inference, or its output was invalid."""


class ImageUploadNotSettledError(ImageProcessingError):
    """The upload URL still permits overwriting the original object."""

    retryable = True
