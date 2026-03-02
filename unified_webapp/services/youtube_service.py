from __future__ import annotations

from collections import Counter
from itertools import islice
from typing import Any

import torch
import torch.nn.functional as F
from transformers import AutoModelForSequenceClassification, AutoTokenizer
from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader

_SENTIMENT_MODEL_NAME = "bhadresh-savani/distilbert-base-uncased-emotion"
_HATE_MODEL_NAME = "Hate-speech-CNERG/tamil-codemixed-abusive-MuRIL"

_sentiment_bundle: tuple[Any, Any] | None = None
_hate_bundle: tuple[Any, Any] | None = None


class YoutubeAnalysisError(RuntimeError):
    pass


def _load_sentiment_bundle() -> tuple[Any, Any]:
    global _sentiment_bundle
    if _sentiment_bundle is None:
        tokenizer = AutoTokenizer.from_pretrained(_SENTIMENT_MODEL_NAME)
        model = AutoModelForSequenceClassification.from_pretrained(_SENTIMENT_MODEL_NAME)
        _sentiment_bundle = (tokenizer, model)
    return _sentiment_bundle


def _load_hate_bundle() -> tuple[Any, Any]:
    global _hate_bundle
    if _hate_bundle is None:
        tokenizer = AutoTokenizer.from_pretrained(_HATE_MODEL_NAME)
        model = AutoModelForSequenceClassification.from_pretrained(_HATE_MODEL_NAME)
        _hate_bundle = (tokenizer, model)
    return _hate_bundle


def _fetch_comments(video_url: str, max_comments: int) -> list[dict[str, Any]]:
    downloader = YoutubeCommentDownloader()
    iterator = downloader.get_comments_from_url(video_url, sort_by=SORT_BY_POPULAR)

    comments: list[dict[str, Any]] = []
    for item in islice(iterator, max_comments):
        text = (item.get("text") or "").strip()
        if not text:
            continue

        comments.append(
            {
                "author": item.get("author"),
                "comment": text,
                "channel": item.get("channel"),
            }
        )

    if not comments:
        raise YoutubeAnalysisError("No comments were extracted for this YouTube URL")

    return comments


def _predict(
    texts: list[str],
    tokenizer: Any,
    model: Any,
    batch_size: int = 64,
    max_length: int = 256,
) -> torch.Tensor:
    all_probs = []
    model.eval()

    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        inputs = tokenizer(
            batch,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=max_length,
        )
        with torch.no_grad():
            logits = model(**inputs).logits
            probs = F.softmax(logits, dim=-1)
        all_probs.append(probs)

    return torch.cat(all_probs, dim=0)


def analyze_sentiment(video_url: str, max_comments: int = 300) -> dict[str, Any]:
    max_comments = max(1, int(max_comments))
    data = _fetch_comments(video_url=video_url, max_comments=max_comments)

    tokenizer, model = _load_sentiment_bundle()
    texts = [item["comment"] for item in data]
    probs = _predict(texts=texts, tokenizer=tokenizer, model=model, max_length=128)

    id2label = model.config.id2label
    labels = [id2label[idx] for idx in sorted(id2label)]

    details = []
    counts = Counter()
    for idx, row in enumerate(data):
        pred_index = int(torch.argmax(probs[idx]).item())
        label = id2label[pred_index]
        counts[label] += 1
        details.append(
            {
                "author": row["author"],
                "comment": row["comment"],
                "emotion": label,
            }
        )

    return {
        "total_comments": len(data),
        "categories": labels,
        "counts": [counts[label] for label in labels],
        "comments_with_emotions": details,
    }


def analyze_hate_speech(video_url: str, max_comments: int = 300) -> dict[str, Any]:
    max_comments = max(1, int(max_comments))
    data = _fetch_comments(video_url=video_url, max_comments=max_comments)

    tokenizer, model = _load_hate_bundle()
    texts = [item["comment"] for item in data]
    probs = _predict(texts=texts, tokenizer=tokenizer, model=model, max_length=256)

    id2label = model.config.id2label
    abusive_index = None
    for index, label in id2label.items():
        if "abusive" in label.lower() and "not" not in label.lower():
            abusive_index = int(index)
            break
    if abusive_index is None:
        abusive_index = 1 if probs.shape[1] > 1 else 0

    labels = [id2label[idx] for idx in sorted(id2label)]
    counts = Counter()

    scored = []
    for idx, row in enumerate(data):
        pred_index = int(torch.argmax(probs[idx]).item())
        label = id2label[pred_index]
        counts[label] += 1

        abusive_probability = float(probs[idx][abusive_index].item() * 100)
        scored.append(
            {
                "author": row["author"],
                "channel": row["channel"],
                "comment": row["comment"],
                "label": label,
                "abusive_probability": round(abusive_probability, 2),
            }
        )

    scored.sort(key=lambda x: x["abusive_probability"], reverse=True)

    return {
        "total_comments": len(data),
        "categories": labels,
        "counts": [counts[label] for label in labels],
        "sorted_comments": scored,
    }
