import base64
from io import BytesIO
from typing import Any

import openai
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from PIL import Image as PILImage
from pydantic import BaseModel, Field

from src.classification.exceptions import ImageClassificationError
from src.clothing_items.constants import ClothingType

RETRYABLE_ERRORS = (
    openai.APITimeoutError,
    openai.APIConnectionError,
    openai.RateLimitError,
    openai.InternalServerError,
)

TYPE_NOTES: dict[ClothingType, str] = {
    ClothingType.RAIN_JACKET: "lightweight waterproof shell, often hooded and packable",
    ClothingType.JACKET: "casual hip-length jacket: zip-up, fleece, denim or bomber",
    ClothingType.COAT: "long, heavy outer layer reaching the thigh or knee: wool, trench, winter coat",
    ClothingType.PUFFER_JACKET: "quilted, insulated with puffy baffles",
    ClothingType.BLAZER: "tailored suit-style jacket",
    ClothingType.VEST: "sleeveless outer layer",
    ClothingType.CASUAL_BOOTS: "everyday ankle boots such as chelsea or western boots",
    ClothingType.HIKING_BOOTS: "ankle-high boots with a lugged trail sole",
    ClothingType.HIKING_SHOES: "low-cut trail shoes with a lugged sole",
    ClothingType.WINTER_BOOTS: "insulated snow boots",
    ClothingType.RAIN_BOOTS: "rubber waterproof boots",
}


def _type_line(member: ClothingType) -> str:
    note = TYPE_NOTES.get(member)
    return f"- {member.value}" + (f": {note}" if note else "")


SYSTEM_PROMPT = (
    "You classify a single clothing item or accessory in a photo into exactly one of "
    "these types:\n"
    + "\n".join(_type_line(member) for member in ClothingType)
    + "\n\nIf several items are visible, classify the most prominent one. Give your "
    "confidence from 0 to 1 that the type is correct."
)


class Classification(BaseModel):
    clothing_type: ClothingType
    confidence: float = Field(ge=0, le=1)


def _data_url(image: PILImage.Image) -> str:
    with BytesIO() as buffer:
        image.convert("RGB").save(buffer, format="JPEG", quality=85)
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def _default_model() -> Any:
    from src.classification.config import get_classification_settings

    settings = get_classification_settings()
    model = ChatOpenAI(
        model=settings.classification_model,
        api_key=settings.openai_api_key,
        use_responses_api=True,
        reasoning={"effort": "low"},
        max_completion_tokens=1024,
        timeout=30,
        max_retries=2,
    )
    return model.with_structured_output(Classification, method="json_schema")


class FashionClassifier:
    def __init__(self, model: Any | None = None):
        self.model = model if model is not None else _default_model()

    async def classify(self, *, image: PILImage.Image) -> tuple[ClothingType, float]:
        messages = [
            SystemMessage(SYSTEM_PROMPT),
            HumanMessage(
                content=[
                    {
                        "type": "image_url",
                        "image_url": {"url": _data_url(image), "detail": "low"},
                    }
                ]
            ),
        ]
        try:
            result = await self.model.ainvoke(messages)
        except RETRYABLE_ERRORS as exc:
            raise ImageClassificationError(
                "OpenAI is temporarily unavailable", retryable=True
            ) from exc
        except Exception as exc:
            raise ImageClassificationError("OpenAI classification failed") from exc

        if not isinstance(result, Classification):
            raise ImageClassificationError("OpenAI returned an unexpected result")
        return result.clothing_type, result.confidence
