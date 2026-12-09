"""3단계: 수집한 목록으로 분류용 데이터셋을 만든다.

라벨 = 처리기관명(ancName). 민원 제목(+본문)을 보고 처리기관을 맞히는 문제로,
국민신문고의 '기관 배정·재이관' 문제와 같은 구조다.

실행:  python ml/build_dataset.py --top-k 15 --min-count 80
"""
import argparse
import json
import re
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

PII = [  # 개인정보 마스킹 (전화번호, 이메일, 주민번호 형태)
    (re.compile(r"\d{2,3}-\d{3,4}-\d{4}"), "<전화>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "<이메일>"),
    (re.compile(r"\d{6}-\d{7}"), "<주민번호>"),
]


def clean(text: str) -> str:
    text = str(text or "")
    for pat, rep in PII:
        text = pat.sub(rep, text)
    text = re.sub(r"<[^>]+>", " ", text) if "<p" in text or "<br" in text else text  # HTML 태그 제거
    return re.sub(r"\s+", " ", text).strip()


def load_details():
    """본문 수집을 했다면 텍스트 필드를 붙인다 (필드명이 확인되면 여기서 지정)."""
    path = RAW / "qna_detail.jsonl"
    out = {}
    if not path.exists():
        return out
    for line in path.open(encoding="utf-8"):
        row = json.loads(line)
        d = json.dumps(row.get("detail"), ensure_ascii=False)
        out[str(row["faqNo"])] = d
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top-k", type=int, default=15, help="건수 상위 기관 수")
    ap.add_argument("--min-count", type=int, default=80, help="기관별 최소 건수")
    ap.add_argument("--eval-size", type=int, default=200, help="직접 검수할 평가셋 크기")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    df = pd.read_json(RAW / "qna_list.jsonl", lines=True, dtype={"faqNo": str, "ancCode": str})
    df = df.drop_duplicates("faqNo")
    df["text"] = df["title"].map(clean)
    df = df[df["text"].str.len() >= 4]
    df = df.drop_duplicates("text")  # 같은 제목 반복 제거 (평가 누수 방지)

    counts = df["ancName"].value_counts()
    keep = counts[counts >= args.min_count].head(args.top_k).index
    data = df[df["ancName"].isin(keep)].copy()
    data = data.rename(columns={"ancName": "label"})
    print(f"전체 {len(df)}건 -> 상위 {len(keep)}개 기관 {len(data)}건 사용")
    print(counts.head(args.top_k + 5).to_string())

    train, test = train_test_split(data, test_size=0.2, stratify=data["label"], random_state=args.seed)
    OUT.mkdir(parents=True, exist_ok=True)
    cols = ["faqNo", "text", "label", "dutySctnNm", "regDate"]
    train[cols].to_csv(OUT / "train.csv", index=False, encoding="utf-8-sig")
    test[cols].to_csv(OUT / "test.csv", index=False, encoding="utf-8-sig")

    # 직접 검수용 평가셋: 테스트셋에서 기관별 균형 있게 추출
    n_per = max(1, args.eval_size // len(keep))
    ev = pd.concat([g.sample(min(len(g), n_per), random_state=args.seed) for _, g in test.groupby("label")])
    ev = ev[cols].assign(label_checked="", note="")
    ev.to_csv(OUT / "eval_to_review.csv", index=False, encoding="utf-8-sig")
    (OUT / "labels.json").write_text(json.dumps(list(keep), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"train {len(train)} / test {len(test)} / 검수용 {len(ev)}건 저장 -> {OUT}")


if __name__ == "__main__":
    main()
