"""Benchmark the sentiment pipeline on a labelled CSV. Read-only.
Usage: python intelligence/benchmark.py sample_data/labelled_holdout.csv
"""
import random
import sys
import time
from collections import Counter
from pathlib import Path

import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from intelligence import sentiment as S  # noqa: E402

CLASSES = ["negative", "neutral", "positive"]
GUARDS = ("empty", "fewer than", "mostly Devanagari", "Hinglish", "sarcasm")


def ci95(flags, n_boot=2000, seed=42):
    """Bootstrap 95% confidence interval for the mean of a list of 0/1 flags."""
    rng, n = random.Random(seed), len(flags)
    if n == 0:
        return float("nan"), float("nan")
    means = sorted(sum(flags[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    return means[int(0.025 * n_boot)], means[int(0.975 * n_boot)]


def pct(x):
    return f"{100 * x:5.1f}%"


def report(name, y_true, y_pred):
    """Strict accuracy (abstain = wrong), coverage, accuracy when answering, macro-F1."""
    n = len(y_true)
    strict = [int(t == p) for t, p in zip(y_true, y_pred)]
    answered = [(t, p) for t, p in zip(y_true, y_pred) if p in CLASSES]
    acc_ans = [int(t == p) for t, p in answered]
    lo, hi = ci95(strict)
    f1 = f1_score(y_true, y_pred, labels=CLASSES, average="macro", zero_division=0)
    print(f"{name:22s} strict={pct(sum(strict)/n)} (95% CI {pct(lo)}-{pct(hi)})  "
          f"coverage={pct(len(answered)/n)}  "
          f"acc_when_answering={pct(sum(acc_ans)/len(acc_ans)) if acc_ans else '  n/a'}  "
          f"macroF1={f1:.3f}")


def vader_only(text):
    try:
        c = S._ANALYZER.polarity_scores(str(text).strip())["compound"]
    except Exception:
        return "uncertain"
    return "positive" if c >= 0.05 else "negative" if c <= -0.05 else "neutral"


def ml_only(text):
    """Raw model prediction with no threshold and no guard rules."""
    try:
        return str(S._get_ml_model().predict([str(text).strip()])[0]).lower()
    except Exception:
        return "uncertain"


def main(path, col="true_sentiment"):
    df = pd.read_csv(path, encoding="utf-8-sig")
    if "reviewed" in df.columns and (df["reviewed"].astype(str).str.lower() != "yes").any():
        print("WARNING: some rows are not reviewed. Treat these numbers as DRAFT.\n")
    df = df[df[col].isin(CLASSES)].reset_index(drop=True)
    y = df[col].tolist()
    n = len(y)

    t0 = time.perf_counter()
    results = [S.get_sentiment(t) for t in df["text"]]
    ms = 1000 * (time.perf_counter() - t0) / max(n, 1)
    y_sys = [r[0] for r in results]
    source = ["ML model" if r[1].startswith("ML") else
              "guard rule" if r[1].startswith(GUARDS) else "rules/VADER" for r in results]

    print(f"File: {path}\nRows with a 3-class label: {n}  |  {ms:.1f} ms per row\n")
    top = Counter(y).most_common(1)[0]
    print(f"Majority-class baseline ('{top[0]}' every time): {pct(top[1]/n)}\n")

    report("FULL SYSTEM", y, y_sys)
    report("VADER only (baseline)", y, [vader_only(t) for t in df["text"]])
    report("ML model only", y, [ml_only(t) for t in df["text"]])

    print("\nBy source of the answer (strict accuracy):")
    for src in ("guard rule", "ML model", "rules/VADER"):
        idx = [i for i, s in enumerate(source) if s == src]
        if idx:
            ok = sum(y[i] == y_sys[i] for i in idx)
            print(f"  {src:12s} rows={len(idx):3d}  correct={ok:3d}  ({pct(ok/len(idx))})")

    labels = CLASSES + ["uncertain"]
    print("\nConfusion matrix (rows = true, columns = predicted):")
    print(" " * 12 + "".join(f"{l[:9]:>11s}" for l in labels))
    for lab, row in zip(CLASSES, confusion_matrix(y, y_sys, labels=labels)[:3]):
        print(f"{lab:12s}" + "".join(f"{v:11d}" for v in row))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sample_data/labelled_holdout.csv")