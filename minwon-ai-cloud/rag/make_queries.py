"""검색 평가용 질의 만들기: FAQ를 '시민이 실제로 쓸 법한 민원 문장'으로 바꿔 쓴다(로컬 LLM).

정답 = 원래 FAQ (같은 제목의 중복 FAQ도 정답으로 인정). 직접 검수 후 사용 (라벨링 500건 이내 원칙).
실행: python -m rag.make_queries --n 150
"""
import argparse
import random
import re
from collections import defaultdict

import pandas as pd

from rag.ollama_client import generate
from rag.retriever import ROOT, load_corpus

PROMPT = """아래는 공공기관의 민원 FAQ입니다. 이 FAQ로 해결될 민원을 일반 시민이 직접 쓴 것처럼 바꿔 쓰세요.
규칙: 1~2문장, 일상적인 말투, 제목의 표현을 그대로 베끼지 말고 상황을 설명하듯이, 기관명은 쓰지 말 것. 민원 문장만 출력.

제목: {title}
질문: {question}

민원:"""


def key(t):
    return re.sub(r"\s+", "", t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=150)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    random.seed(args.seed)
    docs = load_corpus()
    same_title = defaultdict(list)
    for d in docs:
        same_title[key(d["title"])].append(d["id"])
    by_ag = defaultdict(list)
    for d in docs:
        if len(d["question"]) >= 10:
            by_ag[d["agency"]].append(d)
    per = max(1, args.n // len(by_ag))
    sample = [d for ds in by_ag.values() for d in random.sample(ds, min(per, len(ds)))][: args.n]
    out = ROOT / "data" / "processed" / "retrieval_eval.csv"
    rows = []
    for i, d in enumerate(sample, 1):
        q = generate(PROMPT.format(title=d["title"], question=d["question"][:400]), temperature=0.7, max_tokens=120)
        q = q.split("\n")[0].strip().strip('"')
        q = re.sub(r"^\s*(\*\*)?\s*(민원|질문)\s*:?\s*(\*\*)?\s*:?\s*", "", q).strip().strip('"')
        rows.append({"query": q, "gold_id": d["id"], "gold_ids": "|".join(same_title[key(d["title"])]),
                     "agency": d["agency"], "title": d["title"], "query_ok": ""})
        if i % 10 == 0:
            print(f"  {i}/{len(sample)}  예: {q[:60]}", flush=True)
            pd.DataFrame(rows).to_csv(out, index=False, encoding="utf-8-sig")
    pd.DataFrame(rows).to_csv(out, index=False, encoding="utf-8-sig")
    print(f"완료: {len(rows)}건 → {out}  (query_ok 열에 O/X로 검수)")


if __name__ == "__main__":
    main()
