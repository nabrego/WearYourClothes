import torch
from PIL import Image as PILImage
from transformers import CLIPImageProcessorPil, CLIPModel, CLIPTokenizer

from src.clothing_items.constants import ClothingType

# The FashionCLIP weights, loaded directly. The fashion-clip package only wrapped
# this model, and it passes an argument that transformers 5 no longer accepts.
MODEL_NAME = "patrickjohncyh/fashion-clip"

# Types whose plain name reads poorly, or is too vague to tell apart from its
# neighbours, get a more descriptive phrase for the zero-shot labels.
LABEL_PHRASES = {
    ClothingType.CASUAL_BOOTS: "casual ankle boots, such as chelsea or western boots",
    ClothingType.HIKING_BOOTS: "hiking boots with a lugged trail sole",
    ClothingType.WINTER_BOOTS: "insulated winter snow boots",
    ClothingType.RAIN_BOOTS: "rubber rain boots",
}


def _features(output: torch.Tensor | object) -> torch.Tensor:
    # transformers 5 can return a model output object instead of a bare tensor.
    if isinstance(output, torch.Tensor):
        return output
    return output.pooler_output  # type: ignore[attr-defined]


def _normalize(embeddings: torch.Tensor) -> torch.Tensor:
    return embeddings / embeddings.norm(dim=-1, keepdim=True)


class FashionClassifier:
    def __init__(self):
        self.model = CLIPModel.from_pretrained(MODEL_NAME).eval()
        # Loaded separately rather than as a CLIPProcessor, whose call signature
        # doesn't declare return_tensors or padding to type checkers.
        self.tokenizer = CLIPTokenizer.from_pretrained(MODEL_NAME)
        self.image_processor = CLIPImageProcessorPil.from_pretrained(MODEL_NAME)
        self.classes = list(ClothingType)
        labels_prompt = [
            f"a photo of {LABEL_PHRASES.get(member, 'a ' + member.value.replace('_', ' '))}."
            for member in self.classes
        ]

        inputs = self.tokenizer(labels_prompt, return_tensors="pt", padding=True)
        with torch.inference_mode():
            self.label_embeddings = _normalize(
                _features(self.model.get_text_features(**inputs))
            )

    def classify(self, *, image: PILImage.Image) -> tuple[ClothingType, float]:
        inputs = self.image_processor([image.convert("RGB")], return_tensors="pt")
        with torch.inference_mode():
            image_embeddings = _normalize(
                _features(self.model.get_image_features(**inputs))
            )

        scores = (self.label_embeddings @ image_embeddings.T)[:, 0]

        best_index = int(scores.argmax())

        return self.classes[best_index], float(scores[best_index])
