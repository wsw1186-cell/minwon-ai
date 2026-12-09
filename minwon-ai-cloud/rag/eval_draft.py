"""5주차: 답변 초안 생성 평가 (로컬 LLM, 오프라인).
- 비교 1: 참고 사례 수 k=3 vs k=5
- 비교 2: 근거 검증 전(LLM 원문) vs 후(회신문) — '근거에 없는 숫자' 비율로 환각 감소 확인
- 비교 3: 검증 임계값(0.10~0.30) — 같은 원문을 다시 채점하므로 추가 생성 없음
중간에 끊겨도 다시 실행하면 이어서 진행(logs/draft_runs.jsonl).
실행: python -m rag.eval_draft --n 40 --ks 3,5
"""
import argparse
import json
import re
import time
from pathlib import Path

import pandas as pd

from rag.pipeline import MinwonAssistant, build_context, PROMPT, verify_sentences
from rag.ollama_client import generate

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "logs" / "draft_runs.jsonl"
RUNS_V2 = ROOT / "logs" / "draft_runs_v2.jsonl"  # 개선판: 같은 주제 사례만 + 새 프롬프트
THRESHOLDS = [0.10, 0.14, 0.18, 0.22, 0.26, 0.30]
NUM = re.compile(r"\d[\d,.\-]*\d|\d")


def unsupported_numbers(text, context):
    """문장 속 숫자 중 근거(context)에 없는 것 — 날짜·금액·전화번호 등 지어낸 사실의 대표적 신호."""
    return [n for n in NUM.findall(text) if n not in context]


def sample(n):
    ev = pd.read_csv(ROOT / "data" / "processed" / "retrieval_eval.csv", dtype=str).fillna("")
    ev = ev[ev["query_ok"] != "X"]
    per = max(1, n // ev["agency"].nunique())  # 기관별 고르게
    s = ev.groupby("agency", group_keys=False).apply(lambda g: g.sample(min(len(g), per), random_state=0))
    if len(s) < n:
        s = pd.concat([s, ev.drop(s.index).sample(n - len(s), random_state=0)])
    return s.head(n).reset_index(drop=True)


def run(n, ks):
    done = set()
    if RUNS.exists():
        for line in RUNS.open(encoding="utf-8"):
            try:
                r = json.loads(line)
                done.add((r["qid"], r["k"]))
            except json.JSONDecodeError:
                continue
    ev = sample(n)
    a = MinwonAssistant()
    with RUNS.open("a", encoding="utf-8") as f:
        for qid, row in ev.iterrows():
            hits_all = a.search(row["query"], k=max(ks))
            for k in ks:
                if (qid, k) in done:
                    continue
                hits = hits_all[:k]
                ctx = build_context(hits)
                t = time.time()
                raw = generate(PROMPT.format(agency=row["agency"], query=row["query"], context=ctx),
                               temperature=0.1, max_tokens=400)
                rec = {"qid": qid, "k": k, "query": row["query"], "agency": row["agency"],
                       "gold_in_ctx": any(h["id"] in row["gold_ids"].split("|") for h in hits),
                       "sec": round(time.time() - t, 1), "raw": raw, "context": ctx,
                       "hit_ids": [h["id"] for h in hits]}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                print(f"[{qid + 1}/{len(ev)}] k={k} {rec['sec']}s", flush=True)
    return a


def score(a):
    by_id = {d["id"]: d for d in a.retriever.docs}
    rows = [json.loads(l) for l in RUNS.open(encoding="utf-8") if l.strip()]
    out, review = [], []
    for r in rows:
        hits = [by_id[i] for i in r["hit_ids"] if i in by_id]
        allk, _ = verify_sentences(r["raw"], hits, threshold=-1)  # 모든 문장의 최고 유사도
        n_sent = len(allk)
        raw_bad = sum(bool(unsupported_numbers(s["clean"], r["context"])) for s in allk)
        rec = {"k": r["k"], "sec": r["sec"], "gold_in_ctx": r["gold_in_ctx"], "n_sent": n_sent,
               "raw_bad_num": raw_bad}
        for th in THRESHOLDS:
            kept = [s for s in allk if s["score"] >= th]
            rec[f"kept@{th}"] = len(kept)
            rec[f"bad@{th}"] = sum(bool(unsupported_numbers(s["clean"], r["context"])) for s in kept)
        out.append(rec)
        if r["k"] == 5:
            kept = [s["clean"] for s in allk if s["score"] >= 0.18]
            drop = [s["clean"] for s in allk if s["score"] < 0.18]
            review.append({"qid": r["qid"], "agency": r["agency"], "query": r["query"],
                           "채택문장": " ".join(f"({i}) {x}" for i, x in enumerate(kept, 1)),
                           "제외문장": " ".join(f"({i}) {x}" for i, x in enumerate(drop, 1)),
                           "초안판정(정확/부분/오류)": "", "제외판정(옳게/잘못)": "", "메모": ""})
    return pd.DataFrame(out), pd.DataFrame(review)


def report(df):
    lines = ["# 5주차 답변 초안 생성 평가", "",
             f"- 평가 민원 {df['k'].value_counts().max()}건(검색 평가셋 중 검수 통과분, 기관별 고르게 추출), 로컬 LLM EXAONE 3.5 2.4B",
             "- 근거 연결 문장: 과거 답변·법령 문장과의 문자 n-gram 유사도가 임계값 이상인 문장",
             "- 근거 없는 숫자: 문장 속 숫자(날짜·금액·전화번호 등)가 참고 사례에 없는 경우 → 지어낸 사실의 신호", ""]
    lines += ["## 1. 참고 사례 수 비교 (임계값 0.18)", "",
              "| k | 정답 사례 포함률 | 생성 문장 수 | 근거 연결 문장 비율 | 초안 없음(전부 제외) | 평균 생성 시간(초) |",
              "|---|---|---|---|---|---|"]
    res = {}
    for k, g in df.groupby("k"):
        link = g["kept@0.18"].sum() / max(1, g["n_sent"].sum())
        none = (g["kept@0.18"] == 0).mean()
        res[int(k)] = {"gold_in_ctx": g["gold_in_ctx"].mean(), "n_sent": g["n_sent"].mean(), "link": link,
                       "no_draft": none, "sec": g["sec"].mean()}
        lines.append(f"| {k} | {g['gold_in_ctx'].mean():.1%} | {g['n_sent'].mean():.2f} | {link:.1%} | {none:.1%} | {g['sec'].mean():.1f} |")
    lines += ["", "## 2. 근거 검증 전후 — 근거 없는 숫자가 든 문장", "",
              "| k | 검증 전(LLM 원문) | 검증 후(회신문, 0.18) |", "|---|---|---|"]
    for k, g in df.groupby("k"):
        b0 = g["raw_bad_num"].sum() / max(1, g["n_sent"].sum())
        b1 = g["bad@0.18"].sum() / max(1, g["kept@0.18"].sum())
        res[int(k)].update(bad_before=b0, bad_after=b1)
        lines.append(f"| {k} | {b0:.1%} ({g['raw_bad_num'].sum()}문장) | {b1:.1%} ({g['bad@0.18'].sum()}문장) |")
    lines += ["", "## 3. 검증 임계값 비교 (k=5)", "",
              "| 임계값 | 남는 문장 비율 | 초안 없음 | 근거 없는 숫자 문장 비율 |", "|---|---|---|---|"]
    g = df[df["k"] == df["k"].max()]
    for th in THRESHOLDS:
        kept = g[f"kept@{th}"].sum()
        lines.append(f"| {th:.2f} | {kept / max(1, g['n_sent'].sum()):.1%} | {(g[f'kept@{th}'] == 0).mean():.1%} | "
                     f"{g[f'bad@{th}'].sum() / max(1, kept):.1%} |")
    lines += ["", "## 4. 담당자 검수", "",
              "- `reports/week5_draft_review.csv`에서 k=5 초안을 정확/부분/오류로, 제외 문장을 옳게/잘못 제외로 판정 (검수량 누적 500건 이내)", ""]
    (ROOT / "reports" / "week5_draft_eval.md").write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "reports" / "week5_draft_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=40)
    p.add_argument("--ks", default="3,5")
    p.add_argument("--score-only", action="store_true")
    args = p.parse_args()
    ks = [int(x) for x in args.ks.split(",")]
    a = MinwonAssistant() if args.score_only else run(args.n, ks)
    df, review = score(a)
    review.to_csv(ROOT / "reports" / "week5_draft_review.csv", index=False, encoding="utf-8-sig",
                  quoting=1, lineterminator="\r\n")  # 엑셀에서 한 줄 = 한 건
    report(df)
