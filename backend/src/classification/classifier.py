import torch
from PIL import Image as PILImage
from transformers import CLIPImageProcessorPil, CLIPModel, CLIPTokenizer

from src.clothing_items.constants import ClothingType

# The FashionCLIP weights, loaded directly. The fashion-clip package only wrapped
# this model, and it passes an argument that transformers 5 no longer accepts.
MODEL_NAME = "patrickjohncyh/fashion-clip"

# Types whose plain name reads poorly, or is too vague to tell apart from its
# neighbours, get a more descriptive phrase for the zero-shot labels.
LABEL_PHRASES: dict[ClothingType, list[str]] = {
    ClothingType.RAIN_JACKET: [
        "a lightweight waterproof nylon rain jacket with a hood",
        "a rain shell windbreaker",
        "a hooded packable rain jacket",
    ],
    ClothingType.JACKET: [
        "a casual zip-up jacket",
        "a fleece jacket",
        "a sherpa fleece zip jacket",
        "a denim or bomber jacket",
    ],
    ClothingType.COAT: [
        "a long heavy wool overcoat",
        "a knee-length trench coat",
        "a long winter coat",
    ],
    ClothingType.PUFFER_JACKET: [
        "a quilted puffer jacket",
        "a down jacket with puffy baffles",
    ],
    ClothingType.BLAZER: ["a tailored suit blazer"],
    ClothingType.VEST: ["a sleeveless vest"],
    ClothingType.CASUAL_BOOTS: ["casual ankle boots, such as chelsea or western boots"],
    ClothingType.HIKING_BOOTS: ["hiking boots with a lugged trail sole"],
    ClothingType.WINTER_BOOTS: ["insulated winter snow boots"],
    ClothingType.RAIN_BOOTS: ["rubber rain boots"],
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
        phrases = [
            LABEL_PHRASES.get(member, ["a " + member.value.replace("_", " ")])
            for member in self.classes
        ]
        prompts = [f"a photo of {phrase}." for group in phrases for phrase in group]

        inputs = self.tokenizer(prompts, return_tensors="pt", padding=True)
        with torch.inference_mode():
            prompt_embeddings = _normalize(
                _features(self.model.get_text_features(**inputs))
            )
        groups = prompt_embeddings.split([len(group) for group in phrases])
        self.label_embeddings = _normalize(
            torch.stack([group.mean(dim=0) for group in groups])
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
