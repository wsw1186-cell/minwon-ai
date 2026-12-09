"""4단계: 베이스라인 분류기 (TF-IDF 문자 n-gram + 로지스틱 회귀).

실행:  python ml/baseline_tfidf.py
"""
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"


def main():
    train = pd.read_csv(DATA / "train.csv")
    test = pd.read_csv(DATA / "test.csv")
    model = make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2, sublinear_tf=True),
        LogisticRegression(max_iter=2000, C=5.0, class_weight="balanced"),
    )
    model.fit(train["text"], train["label"])
    pred = model.predict(test["text"])

    acc = accuracy_score(test["label"], pred)
    mf1 = f1_score(test["label"], pred, average="macro")
    print(f"정확도 {acc:.3f} / macro-F1 {mf1:.3f}  (train {len(train)}, test {len(test)})")
    print(classification_report(test["label"], pred, zero_division=0))

    MODELS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    joblib.dump(model, MODELS / "baseline_tfidf.joblib")
    errors = test.assign(pred=pred)
    errors[errors["label"] != errors["pred"]].head(100).to_csv(
        REPORTS / "baseline_errors.csv", index=False, encoding="utf-8-sig")
    (REPORTS / "baseline_metrics.json").write_text(json.dumps(
        {"model": "tfidf_char2-4_logreg", "accuracy": round(acc, 4), "macro_f1": round(mf1, 4),
         "n_train": len(train), "n_test": len(test)}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"모델 -> {MODELS / 'baseline_tfidf.joblib'}, 결과 -> {REPORTS}")


if __name__ == "__main__":
    main()
