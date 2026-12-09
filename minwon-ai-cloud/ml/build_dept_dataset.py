"""부서 분류 데이터셋: 한 기관 안에서 민원을 '담당 국(局) 단위'로 배정하는 문제.

- 부서명이 너무 잘게 나뉘어(예: 국세청 286건 → 134개 부서) 그대로는 학습이 안 되므로 상위 조직(국·실) 단위로 묶는다.
- 지역 지원청처럼 '내용이 아니라 지역'으로 갈리는 단위는 지역을 떼고 기능(국)만 남긴다.

실행:  python ml/build_dept_dataset.py --agency 식품의약품안전처
       python ml/build_dept_dataset.py --agency 서울특별시교육청
"""
import argparse
import json
import re
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "qna_detail.jsonl"
SLUG = {"식품의약품안전처": "mfds", "서울특별시교육청": "sen"}


def unit_of(dept: str, agency: str) -> str:
    parts = (dept or "").replace(agency, "").split()
    if not parts:
        return ""
    first = parts[0]
    # 지역 교육지원청 → 지역을 떼고 기능 단위(행정지원국/교육지원국 등)만 사용
    if first.endswith("교육지원청"):
        return "교육지원청-" + (parts[1] if len(parts) > 1 else "기타")
    # 도서관·연구원 등 직속기관은 하나로 묶음
    if re.search(r"(도서관|교육원|연구정보원|교육연수원|학생교육원)$", first):
        return "직속기관"
    return first


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agency", required=True)
    ap.add_argument("--min-count", type=int, default=30)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    rows = [json.loads(l) for l in RAW.open(encoding="utf-8")]
    df = pd.DataFrame([r for r in rows if r["ancName"] == args.agency])
    df["label"] = [unit_of(d, args.agency) for d in df["deptName"]]
    df["question"] = df["question"].fillna("").str.slice(0, 1000)
    df["text_title"] = df["title"].fillna("").str.strip()
    df["text_full"] = (df["text_title"] + " " + df["question"]).str.strip()
    df = df[df["text_title"].str.len() >= 4]
    # 같은 제목이 학습/테스트에 동시에 들어가면 점수가 부풀려지므로(데이터 누수) 제목 기준 중복 제거
    df["_key"] = df["text_title"].str.replace(r"\s+", "", regex=True)
    df = df.drop_duplicates("_key").drop(columns="_key")

    counts = df["label"].value_counts()
    keep = counts[counts >= args.min_count].index
    data = df[df["label"].isin(keep)].copy()
    print(f"{args.agency}: {len(df)}건 → 라벨 {len(keep)}개, {len(data)}건 사용 (건수 {args.min_count} 미만 라벨 {len(counts) - len(keep)}개 제외)")
    print(counts[counts >= args.min_count].to_string())

    out = ROOT / "data" / "processed" / f"dept_{SLUG.get(args.agency, 'x')}"
    out.mkdir(parents=True, exist_ok=True)
    train, test = train_test_split(data, test_size=0.2, stratify=data["label"], random_state=args.seed)
    cols = ["faqNo", "text_title", "text_full", "label", "deptName", "answer", "laws"]
    train[cols].to_csv(out / "train.csv", index=False, encoding="utf-8-sig")
    test[cols].to_csv(out / "test.csv", index=False, encoding="utf-8-sig")
    # 직접 검수용 (라벨링 500건 이내 원칙에 맞춰 기관당 최대 150건)
    n_per = max(1, 150 // len(keep))
    ev = pd.concat([g.sample(min(len(g), n_per), random_state=args.seed) for _, g in test.groupby("label")])
    ev[["faqNo", "text_title", "label", "deptName"]].assign(label_ok="", correct_label="").to_csv(
        out / "eval_to_review.csv", index=False, encoding="utf-8-sig")
    print(f"train {len(train)} / test {len(test)} / 검수용 {len(ev)}건 → {out}")


if __name__ == "__main__":
    main()
