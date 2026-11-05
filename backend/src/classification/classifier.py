import numpy as np
from fashion_clip.fashion_clip import FashionCLIP
from PIL import Image as PILImage

from src.clothing_items.constants import ClothingType


class FashionClassifier:
    def __init__(self):
        self.fclip = FashionCLIP('fashion-clip')
        self.classes = list(ClothingType)
        labels_prompt = [
            f"a photo of a {member.value.replace('_', ' ')}."
            for member in self.classes
        ]

        label_embeddings = self.fclip.encode_text(labels_prompt, batch_size=32)
        self.label_embeddings = label_embeddings / np.linalg.norm(label_embeddings, axis=-1, keepdims=True)


    def classify(self, *, image: PILImage.Image) -> tuple[ClothingType, float]:
        image_embeddings = self.fclip.encode_images(
            [image.convert('RGB')],
            batch_size=1
        )
        image_embeddings = image_embeddings / np.linalg.norm(
            image_embeddings,
            axis=-1,
            keepdims=True
        )

        scores = self.label_embeddings.dot(image_embeddings.T)[:, 0]

        best_index = int(scores.argmax())

        return self.classes[best_index], float(scores[best_index])
