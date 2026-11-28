"""Binary validation metrics and threshold selection."""
import numpy as np
from sklearn.metrics import (average_precision_score, balanced_accuracy_score,
                             confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)


def select_threshold(labels, probabilities, *, preferred=0.5):
    """Maximise validation balanced accuracy over distinct scores."""
    labels = np.asarray(labels)
    probabilities = np.asarray(probabilities)
    order = np.argsort(-probabilities, kind="stable")
    truths = labels[order]
    scores = probabilities[order]
    last_of_score = np.r_[scores[:-1] != scores[1:], True]
    positives = truths.sum()
    negatives = len(truths) - positives
    tp = np.cumsum(truths)[last_of_score]
    fp = np.cumsum(1 - truths)[last_of_score]
    values = (tp / positives + 1 - fp / negatives) / 2
    thresholds = scores[last_of_score]
    candidates = np.flatnonzero(np.isclose(values, values.max(), rtol=0, atol=1e-12))
    if preferred is None:
        # Prefer the higher threshold on ties and place it between neighbouring scores.
        best = candidates[0]
        high = thresholds[best]
        return float((high + thresholds[best + 1]) / 2 if best + 1 < len(thresholds) else high)
    return float(min(thresholds[candidates], key=lambda value: (abs(value - preferred), value)))


def binary_score_metrics(labels, probabilities, threshold):
    labels = np.asarray(labels)
    probabilities = np.asarray(probabilities)
    predicted = probabilities >= threshold
    tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
    return {
        "accuracy": float(np.mean(predicted == labels)),
        "balanced_accuracy": float(balanced_accuracy_score(labels, predicted)),
        "precision": float(precision_score(labels, predicted, zero_division=0)),
        "recall": float(recall_score(labels, predicted, zero_division=0)),
        "f1": float(f1_score(labels, predicted, zero_division=0)),
        "specificity": float(tn / (tn + fp)),
        "auroc": float(roc_auc_score(labels, probabilities)),
        "average_precision": float(average_precision_score(labels, probabilities)),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "false_positive_rate": float(fp / (tn + fp)),
        "false_negative_rate": float(fn / (fn + tp)),
    }


def validation_metrics(labels, probabilities, threshold=0.5):
    values = binary_score_metrics(labels, probabilities, threshold)
    labels = np.asarray(labels)
    probabilities = np.asarray(probabilities)
    bins = np.minimum((probabilities * 10).astype(int), 9)
    values["ece_10"] = sum(float(abs(probabilities[in_bin].mean() - labels[in_bin].mean()) *
                                 in_bin.mean())
                           for index in range(10) if (in_bin := bins == index).any())
    return values
