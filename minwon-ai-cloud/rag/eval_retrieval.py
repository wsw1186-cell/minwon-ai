"""검색 실험: BM25 vs 임베딩 vs 하이브리드 (Recall@1, Recall@5, MRR@10).
실행: python -m rag.eval_retrieval
"""
import json

import pandas as pd

from rag.retriever import ROOT, Retriever


def main():
    ev = pd.read_csv(ROOT / "data" / "processed" / "retrieval_eval.csv", dtype=str).fillna("")
    if "query_ok" in ev and (ev["query_ok"].str.upper() == "X").any():
        ev = ev[ev["query_ok"].str.upper() != "X"]  # 검수에서 X 표시한 질의 제외
    r = Retriever()
    modes = ["bm25"] + (["dense", "hybrid"] if r.emb is not None else [])
    res = {}
    for m in modes:
        r1 = r5 = mrr = 0.0
        for _, row in ev.iterrows():
            gold = set(row["gold_ids"].split("|"))
            hits = [h["id"] for h in r.search(row["query"], k=10, mode=m)]
            ranks = [i + 1 for i, h in enumerate(hits) if h in gold]
            first = ranks[0] if ranks else None
            r1 += first == 1
            r5 += bool(first and first <= 5)
            mrr += 1 / first if first else 0
        n = len(ev)
        res[m] = {"Recall@1": round(r1 / n, 3), "Recall@5": round(r5 / n, 3), "MRR@10": round(mrr / n, 3)}
        print(m, res[m], flush=True)
    res["n_queries"] = len(ev)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "week3_retrieval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(pd.DataFrame({k: v for k, v in res.items() if isinstance(v, dict)}).T.to_string())


if __name__ == "__main__":
    main()
