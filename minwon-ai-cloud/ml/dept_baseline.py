"""부서 분류 베이스라인: 입력 텍스트(제목만 vs 제목+질문 본문)에 따른 성능 비교.

실행:  python ml/dept_baseline.py --dataset dept_mfds
"""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]


def model():
    return make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2, sublinear_tf=True, max_features=200000),
        LogisticRegression(max_iter=3000, C=5.0, class_weight="balanced"),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    args = ap.parse_args()
    d = ROOT / "data" / "processed" / args.dataset
    train, test = pd.read_csv(d / "train.csv").fillna(""), pd.read_csv(d / "test.csv").fillna("")
    results = {}
    for field in ["text_title", "text_full"]:
        m = model().fit(train[field], train["label"])
        pred = m.predict(test[field])
        acc, mf1 = accuracy_score(test["label"], pred), f1_score(test["label"], pred, average="macro")
        results[field] = {"accuracy": round(acc, 4), "macro_f1": round(mf1, 4)}
        print(f"\n=== {args.dataset} / 입력={field}: 정확도 {acc:.3f}, macro-F1 {mf1:.3f} ===")
        print(classification_report(test["label"], pred, zero_division=0))
        if field == "text_full":
            (ROOT / "models").mkdir(exist_ok=True)
            joblib.dump(m, ROOT / "models" / f"{args.dataset}_tfidf.joblib")
            err = test.assign(pred=pred)
            (ROOT / "reports").mkdir(exist_ok=True)
            err[err.label != err.pred][["text_title", "label", "pred", "deptName"]].head(100).to_csv(
                ROOT / "reports" / f"{args.dataset}_errors.csv", index=False, encoding="utf-8-sig")
    results.update(n_train=len(train), n_test=len(test), n_labels=train["label"].nunique())
    (ROOT / "reports" / f"{args.dataset}_baseline.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False))


if __name__ == "__main__":
    main()
