from typing import ClassVar

import pytest

from ml.prediction.spam_predictor import SpamPredictor


def test_spam_predictor_loads():
    predictor = SpamPredictor()

    assert predictor.model is not None


def test_default_threshold():
    predictor = SpamPredictor()

    assert predictor.threshold == 0.50


def test_custom_threshold():
    predictor = SpamPredictor(threshold=0.70)

    assert predictor.threshold == 0.70


def test_invalid_threshold_below_zero():
    with pytest.raises(ValueError):
        SpamPredictor(threshold=-0.1)


def test_invalid_threshold_above_one():
    with pytest.raises(ValueError):
        SpamPredictor(threshold=1.1)


def test_spam_email_prediction():
    predictor = SpamPredictor()

    result = predictor.predict(
        "Congratulations! You won $5000. Click here immediately."
    )

    assert result["label"] == "spam"
    assert 0.0 <= result["spam_probability"] <= 1.0
    assert 0.0 <= result["ham_probability"] <= 1.0


def test_normal_email_prediction():
    predictor = SpamPredictor()

    result = predictor.predict(
        "Hello John, thank you for your email. Regards, Alice."
    )

    assert result["label"] == "ham"
    assert 0.0 <= result["spam_probability"] <= 1.0
    assert 0.0 <= result["ham_probability"] <= 1.0


def test_empty_email_prediction():
    predictor = SpamPredictor()

    result = predictor.predict("")

    assert result["label"] == "ham"
    assert result["spam_probability"] == 0.0
    assert result["ham_probability"] == 1.0


def test_non_string_email_raises_type_error():
    predictor = SpamPredictor()

    with pytest.raises(TypeError):
        predictor.predict(None)


def test_spam_predictor_threshold_boundary():
    predictor = SpamPredictor(threshold=0.50)

    class MockModel:
        classes_: ClassVar[list[str]] = ["ham", "spam"]

        def __init__(self, spam_probability):
            self.spam_probability = spam_probability

        def predict_proba(self, texts):
            return [[
                1.0 - self.spam_probability,
                self.spam_probability
            ]]

    test_cases = [
        (0.4999, "ham"),
        (0.5000, "ham"),
        (0.5001, "spam"),
    ]

    for probability, expected_label in test_cases:
        predictor.model = MockModel(probability)

        result = predictor.predict("Test email message")

        assert result["label"] == expected_label, (
            f"Probability {probability}: expected {expected_label}, "
            f"got {result['label']}"
        )
