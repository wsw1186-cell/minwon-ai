"""5주차 개선판 평가: 같은 40건(k=5)을 개선 파이프라인으로 다시 생성해 개선 전과 비교.
개선 내용: ① 1순위 사례와 같은 주제의 사례만 근거로 사용(문서 임베딩 유사도 ≥ 0.72)
          ② 프롬프트: [1] 중심 답변, 주어·의무 대상 유지, 출처 문구 금지
          ③ 후처리: '[근거]' 등 내부 표기 제거, 짧은 조각·메뉴 경로 조각 제외
실행: python -m rag.eval_draft_v2   (중간에 끊겨도 이어서 진행)
"""
import csv
import json
import time

import pandas as pd

from rag.eval_draft import ROOT, RUNS, RUNS_V2, unsupported_numbers
from rag.ollama_client import generate
from rag.pipeline import PROMPT, MinwonAssistant, build_context, verify_sentences


def main():
    base = [json.loads(l) for l in RUNS.open(encoding="utf-8") if l.strip()]
    base = {r["qid"]: r for r in base if r["k"] == 5}
    done = set()
    if RUNS_V2.exists():
        for l in RUNS_V2.open(encoding="utf-8"):
            try:
                done.add(json.loads(l)["qid"])
            except json.JSONDecodeError:
                pass
    a = MinwonAssistant()
    by_id = {d["id"]: d for d in a.retriever.docs}
    with RUNS_V2.open("a", encoding="utf-8") as f:
        for qid, r in sorted(base.items()):
            if qid in done:
                continue
            hits = [dict(by_id[i], rank=n) for n, i in enumerate(r["hit_ids"], 1) if i in by_id]  # 개선 전과 같은 검색 결과
            focus = a.focus(hits)
            ctx = build_context(focus)
            t = time.time()
            raw = generate(PROMPT.format(agency=r["agency"], query=r["query"], context=ctx), temperature=0.1, max_tokens=400)
            f.write(json.dumps({"qid": qid, "query": r["query"], "agency": r["agency"], "raw": raw, "context": ctx,
                                "focus_ids": [h["id"] for h in focus], "sec": round(time.time() - t, 1)},
                               ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{qid + 1}/{len(base)}] 근거 {len(focus)}건 {time.time() - t:.1f}s", flush=True)

    # 집계 + 검토용 CSV
    v2 = {json.loads(l)["qid"]: json.loads(l) for l in RUNS_V2.open(encoding="utf-8") if l.strip()}
    rows, review = [], []
    for qid, r in sorted(v2.items()):
        hits = [by_id[i] for i in r["focus_ids"]]
        allk, _ = verify_sentences(r["raw"], hits, threshold=-1)
        kept = [s for s in allk if s["score"] >= 0.18]
        drop = [s for s in allk if s["score"] < 0.18]
        rows.append({"n_focus": len(hits), "n_sent": len(allk), "kept": len(kept), "sec": r["sec"],
                     "tag_leak": "[근거]" in r["raw"],
                     "bad_num": sum(bool(unsupported_numbers(s["clean"], r["context"])) for s in kept)})
        review.append({"qid": qid, "agency": r["agency"], "query": r["query"],
                       "사용 근거 수": len(hits),
                       "채택문장": " ".join(f"({i}) {s['clean']}" for i, s in enumerate(kept, 1)),
                       "제외문장": " ".join(f"({i}) {s['clean']}" for i, s in enumerate(drop, 1)),
                       "초안판정(정확/부분/오류)": "", "제외판정(옳게/잘못)": "", "판정 사유": "", "검토 확인(확인/수정)": ""})
    df = pd.DataFrame(rows)
    out = ROOT / "reports" / "week5_draft_review_v2.csv"
    judged = out.exists() and pd.read_csv(out, dtype=str).fillna("").iloc[:, 6].str.strip().any()
    if judged:
        print("검토 CSV에 판정이 있어 덮어쓰지 않음")
    else:
        pd.DataFrame(review).to_csv(out, index=False, encoding="utf-8-sig", quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    print(f"\n평균 사용 근거 {df.n_focus.mean():.2f}건 · 문장 {df.n_sent.mean():.2f} · 채택 비율 {df.kept.sum() / max(1, df.n_sent.sum()):.1%}"
          f" · 초안 없음 {(df.kept == 0).mean():.1%} · LLM 원문 '[근거]' 표기 {df.tag_leak.mean():.1%} · 평균 {df.sec.mean():.1f}초")


if __name__ == "__main__":
    main()
