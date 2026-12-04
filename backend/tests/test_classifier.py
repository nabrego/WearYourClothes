import unittest
from unittest.mock import AsyncMock, Mock

import httpx
import openai
from PIL import Image as PILImage

from src.classification.classifier import Classification, FashionClassifier
from src.classification.exceptions import ImageClassificationError
from src.clothing_items.constants import ClothingType


def status_error(cls, status: int):
    request = httpx.Request("POST", "https://api.openai.com/v1/responses")
    response = httpx.Response(status, request=request)
    return cls("error", response=response, body=None)


class FashionClassifierTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.model = Mock()
        self.model.ainvoke = AsyncMock(
            return_value=Classification(
                clothing_type=ClothingType.RAIN_JACKET, confidence=0.9
            )
        )
        self.classifier = FashionClassifier(model=self.model)
        self.image = PILImage.new("RGB", (40, 60), "red")

    async def test_returns_type_and_confidence(self):
        result = await self.classifier.classify(image=self.image)
        self.assertEqual(result, (ClothingType.RAIN_JACKET, 0.9))

    async def test_sends_image_as_low_detail_jpeg_data_url(self):
        await self.classifier.classify(image=self.image)
        messages = self.model.ainvoke.await_args.args[0]
        part = messages[1].content[0]
        self.assertEqual(part["type"], "image_url")
        self.assertTrue(part["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertEqual(part["image_url"]["detail"], "low")
        self.assertIn("rain_jacket", messages[0].content)

    async def test_transient_openai_errors_are_retryable(self):
        request = httpx.Request("POST", "https://api.openai.com/v1/responses")
        for error in (
            status_error(openai.RateLimitError, 429),
            status_error(openai.InternalServerError, 500),
            openai.APIConnectionError(request=request),
            openai.APITimeoutError(request=request),
        ):
            with self.subTest(error=type(error).__name__):
                self.model.ainvoke.side_effect = error
                with self.assertRaises(ImageClassificationError) as caught:
                    await self.classifier.classify(image=self.image)
                self.assertTrue(caught.exception.retryable)

    async def test_other_failures_are_not_retryable(self):
        for error in (
            status_error(openai.AuthenticationError, 401),
            status_error(openai.BadRequestError, 400),
            ValueError("schema mismatch"),
        ):
            with self.subTest(error=type(error).__name__):
                self.model.ainvoke.side_effect = error
                with self.assertRaises(ImageClassificationError) as caught:
                    await self.classifier.classify(image=self.image)
                self.assertFalse(caught.exception.retryable)

    async def test_unexpected_result_is_rejected(self):
        self.model.ainvoke.return_value = {"clothing_type": "jeans"}
        with self.assertRaises(ImageClassificationError):
            await self.classifier.classify(image=self.image)


if __name__ == "__main__":
    unittest.main()
