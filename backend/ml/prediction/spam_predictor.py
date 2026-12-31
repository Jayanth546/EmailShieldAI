
import os
from pathlib import Path

import joblib

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = (
    BASE_DIR
    / "ml"
    / "models"
    / "spam_model.joblib"
)


class SpamPredictor:
    """
    Machine-learning spam predictor with a
    configurable classification threshold.
    """

    DEFAULT_THRESHOLD = 0.50

    def __init__(
        self,
        model_path=MODEL_PATH,
        threshold=None,
    ):
        self.model_path = Path(model_path)

        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Spam model not found: {self.model_path}"
            )

        if threshold is None:
            threshold = float(
                os.getenv(
                    "SPAM_THRESHOLD",
                    str(self.DEFAULT_THRESHOLD),
                )
            )

        if not 0.0 <= threshold <= 1.0:
            raise ValueError(
                "Spam threshold must be between 0.0 and 1.0"
            )

        self.threshold = float(threshold)

        self.model = joblib.load(self.model_path)

    def predict(self, text: str) -> dict:
        if not isinstance(text, str):
            raise TypeError(
                "Email text must be a string"
            )

        text = text.strip()

        if not text:
            return {
                "label": "ham",
                "spam_probability": 0.0,
                "ham_probability": 1.0,
            }

        probabilities = self.model.predict_proba(
            [text]
        )[0]

        probability_map = dict(
            zip(self.model.classes_, probabilities)
        )

        spam_probability = float(
            probability_map.get("spam", 0.0)
        )

        ham_probability = float(
            probability_map.get("ham", 0.0)
        )

        label = (
            "spam"
            if spam_probability >= self.threshold
            else "ham"
        )

        return {
            "label": label,
            "spam_probability": round(
                spam_probability, 4
            ),
            "ham_probability": round(
                ham_probability, 4
            ),
        }
