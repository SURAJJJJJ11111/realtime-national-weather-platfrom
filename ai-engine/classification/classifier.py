"""
Weather Event Classifier — Phase 4 AI Module 1

Architecture:
  TF-IDF vectorizer (unigrams + bigrams) + Logistic Regression
  7-class classification over cleaned report descriptions.

Usage:
  # Training
  python ai-engine/classification/train.py

  # Inference (called by backend service)
  from classification.classifier import WeatherClassifier
  clf = WeatherClassifier.load("trained_models/classifier_v1.joblib")
  result = clf.predict("Heavy rain causing flooding in low-lying areas")
"""
import os
import re
import joblib
import numpy as np
from datetime import datetime, timezone
from dataclasses import dataclass
from typing import Optional
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import LabelEncoder


CATEGORIES = [
    "Rainfall",
    "Thunderstorm",
    "Flood",
    "Heatwave",
    "Fog",
    "DustStorm",
    "StrongWind",
]

# Minimum confidence threshold; below this → human review required
MIN_CONFIDENCE = 0.55


@dataclass
class ClassificationResult:
    category: str
    confidence: float
    all_scores: dict
    requires_human_review: bool
    model_version: str
    processed_at: str


def _clean_text(text: str) -> str:
    """NLP preprocessing: lowercase, remove punctuation, collapse whitespace."""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


class WeatherClassifier:
    """
    Scikit-learn TF-IDF + Logistic Regression classifier.
    Not keyword matching — learns from labeled training data.
    """

    MODEL_VERSION = "1.0.0"

    # Default model path relative to this file
    _DEFAULT_MODEL = os.path.join(
        os.path.dirname(__file__), "..", "trained_models", "classifier_v1.joblib"
    )

    def __init__(self, model_path: Optional[str] = None, _training_mode: bool = False):
        """
        Initialise the classifier.

        Args:
            model_path: Explicit path to a .joblib model file. If None and
                        _training_mode is False, auto-loads from the default location.
            _training_mode: Set True only by train.py so __init__ does NOT
                            attempt to load a file that doesn't exist yet.
        """
        self.pipeline = Pipeline([
            ("tfidf", TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=10_000,
                min_df=2,
                sublinear_tf=True,
                stop_words="english",
            )),
            # Note: multi_class parameter removed in scikit-learn 1.5+
            # lbfgs handles multinomial natively
            ("clf", LogisticRegression(
                max_iter=1000,
                C=1.0,
                class_weight="balanced",
                random_state=42,
                solver="lbfgs",
            )),
        ])
        self.label_encoder = LabelEncoder()
        self.label_encoder.classes_ = np.array(CATEGORIES)
        self._trained = False
        self.version = "not-loaded"

        if _training_mode:
            return  # caller will call fit() manually

        # Auto-load from disk
        path = model_path or self._DEFAULT_MODEL
        abs_path = os.path.abspath(path)
        if os.path.exists(abs_path):
            self._load_from_path(abs_path)
        else:
            raise FileNotFoundError(
                f"Trained model not found at {abs_path}. "
                "Run ai-engine/classification/train.py first."
            )

    def _load_from_path(self, path: str):
        data = joblib.load(path)
        self.pipeline = data["pipeline"]
        clf = getattr(self.pipeline, "named_steps", {}).get("clf")
        if clf is not None and not hasattr(clf, "multi_class"):
            clf.multi_class = "auto"
        self.label_encoder = data["label_encoder"]
        self.version = data.get("version", os.path.basename(path).replace("classifier_", "").replace(".joblib", ""))
        self._trained = True

    def fit(self, texts: list, labels: list, version: str = "v1"):
        """Train on a list of (cleaned) descriptions and their category labels."""
        cleaned = [_clean_text(t) for t in texts]
        encoded_labels = self.label_encoder.transform(labels)
        self.pipeline.fit(cleaned, encoded_labels)
        self._trained = True
        self.version = version

    def predict(self, text: str) -> dict:
        """
        Classify a report description.
        Returns a plain dict (JSON-serialisable) with:
          category, confidence, all_scores, requires_human_review,
          model_version, processed_at
        """
        if not self._trained:
            raise RuntimeError("Model not trained. Call fit() or load() first.")

        cleaned = _clean_text(text)
        proba = self.pipeline.predict_proba([cleaned])[0]
        predicted_idx = int(np.argmax(proba))
        confidence = float(proba[predicted_idx])
        category = CATEGORIES[predicted_idx]

        all_scores = {
            CATEGORIES[i]: round(float(p), 4) for i, p in enumerate(proba)
        }

        return {
            "category": category,
            "confidence": round(confidence, 4),
            "all_scores": all_scores,
            "requires_human_review": confidence < MIN_CONFIDENCE,
            "model_version": self.version,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }

    def save(self, path: str):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        joblib.dump(
            {"pipeline": self.pipeline, "label_encoder": self.label_encoder, "version": self.version},
            path,
        )

    @classmethod
    def load(cls, path: str) -> "WeatherClassifier":
        """Load a trained model from disk. Alias kept for backwards compatibility."""
        # Pass model_path so __init__ auto-loads it
        return cls(model_path=path)
