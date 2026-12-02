"""6주차 사용자 테스트: 과제 묶음 만들기 · 결과 기록 · 집계.
- 과제 만들기(최초 1회): python -m rag.user_test build   → app/user_test_tasks.json
- 집계: python -m rag.user_test report                   → reports/week6_user_test.md
"""
import json
import statistics as st
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "app" / "user_test_tasks.json"
LOG = ROOT / "logs" / "user_test.jsonl"
SURVEY = ROOT / "logs" / "user_test_survey.jsonl"

# 세트마다 5주차 개선판 판정이 정확·부분·오류인 민원 1건씩. wrong = 초안 속 틀린 표현(최종본에 남으면 '못 고침')
SETS = {
    1: [{"qid": 28, "label": "정확", "wrong": []},
        {"qid": 27, "label": "부분", "wrong": ["특별법」 제30조"]},
        {"qid": 33, "label": "오류", "wrong": ["신청 기간 내에 반드시"]}],
    2: [{"qid": 24, "label": "정확", "wrong": []},
        {"qid": 15, "label": "부분", "wrong": ["등이 필수입니다"]},
        {"qid": 6, "label": "오류", "wrong": ["가맹점사업자는 반드시 가맹본부와"]}],
}
SURVEY_ITEMS = ["AI 초안이 회신 작성 시간을 줄여 주었다.",
                "초안 내용을 믿을 수 있었다.",
                "문장별 근거 표시가 초안 검토에 도움이 되었다.",
                "AI 초안을 고치는 것이 처음부터 직접 쓰는 것보다 편했다.",
                "실제 업무에서 사용하고 싶다."]


def build():
    from rag.pipeline import compose_reply, verify_sentences
    from rag.retriever import load_corpus
    by_id = {d["id"]: d for d in load_corpus()}
    v1 = {r["qid"]: r for r in map(json.loads, (ROOT / "logs" / "draft_runs.jsonl").open(encoding="utf-8")) if r["k"] == 5}
    v2 = {r["qid"]: r for r in map(json.loads, (ROOT / "logs" / "draft_runs_v2.jsonl").open(encoding="utf-8"))}
    out = {}
    for s, items in SETS.items():
        for it in items:
            q = it["qid"]
            hits = [by_id[i] for i in v1[q]["hit_ids"]]
            focus = [by_id[i] for i in v2[q]["focus_ids"]]
            rank = {h["id"]: n for n, h in enumerate(hits, 1)}
            kept, _ = verify_sentences(v2[q]["raw"], focus)
            agency = v2[q]["agency"] if isinstance(v2[q]["agency"], str) and v2[q]["agency"] not in ("", "nan") else hits[0]["agency"]
            draft = compose_reply(v2[q]["query"], kept, focus, agency)
            for w in it["wrong"]:
                assert w in draft, (q, w)
            out[str(q)] = {**it, "set": s, "query": v2[q]["query"], "agency": agency, "draft": draft,
                           "evidence": [{"sentence": k["clean"], "rank": rank[focus[k["source"] - 1]["id"]],
                                         "text": k["evidence"]} for k in kept],
                           "hits": [{k: h[k] for k in ("title", "agency", "dept", "answer", "laws")} for h in hits]}
    TASKS.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("과제", len(out), "건 →", TASKS)


def plan_for(pid):
    """홀수 번호: 세트1 직접 작성 → 세트2 AI 사용 / 짝수 번호: 세트1 AI 사용 → 세트2 직접 작성 (교차 배정)"""
    first, second = ("manual", "ai") if pid % 2 else ("ai", "manual")
    return [(it["qid"], first) for it in SETS[1]] + [(it["qid"], second) for it in SETS[2]]


def edit_ratio(draft, final):
    return round(1 - SequenceMatcher(None, draft, final).ratio(), 3)


def _append(path, rec):
    path.parent.mkdir(exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def log_task(pid, task, cond, sec, final):
    rec = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": pid, "qid": task["qid"], "label": task["label"],
           "cond": cond, "sec": round(sec, 1), "final": final}
    if cond == "ai":
        rec["edit_ratio"] = edit_ratio(task["draft"], final)
        rec["wrong_left"] = [w for w in task["wrong"] if w in final]
    _append(LOG, rec)
    return rec


def log_survey(pid, scores, good, bad, career):
    _append(SURVEY, {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "pid": pid, "career": career,
                     "scores": scores, "good": good, "bad": bad})


def _load(path):
    if not path.exists():
        return []
    rows = {}
    for line in path.open(encoding="utf-8"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        rows[(r["pid"], r.get("qid"))] = r  # 같은 과제를 다시 제출하면 마지막 기록만 사용
    return list(rows.values())


def _m(xs):
    return f"{st.mean(xs):.1f}" if xs else "-"


def report():
    logs, surveys = _load(LOG), _load(SURVEY)
    pids = sorted({r["pid"] for r in logs})
    L = ["# 6주차 사용자 테스트 결과", "",
         f"- 참가자 {len(pids)}명(설문 응답 {len(surveys)}명), 1인당 민원 6건(직접 작성 3건 · AI 초안 사용 3건, 교차 배정)",
         "- 작성 시간: 민원이 화면에 뜬 때부터 제출까지. AI 초안은 5주차에 미리 생성한 것을 사용(실사용 시 생성 대기 약 15초 추가)", ""]
    L += ["## 1. 건당 작성 시간(초)", "", "| 조건 | 건수 | 평균 | 중앙값 |", "|---|---|---|---|"]
    t = {c: [r["sec"] for r in logs if r["cond"] == c] for c in ("manual", "ai")}
    for c, name in (("manual", "직접 작성"), ("ai", "AI 초안 사용")):
        L.append(f"| {name} | {len(t[c])} | {_m(t[c])} | {st.median(t[c]) if t[c] else '-'} |")
    if t["manual"] and t["ai"] and st.mean(t["manual"]) > 0:
        d = 1 - st.mean(t["ai"]) / st.mean(t["manual"])
        L += ["", f"→ AI 초안 사용 시 평균 작성 시간 {abs(d):.0%} {'단축' if d >= 0 else '증가'}"]
    L += ["", "| 초안 유형 | 직접 작성 평균(초) | AI 사용 평균(초) |", "|---|---|---|"]
    for lab in ("정확", "부분", "오류"):
        a = [r["sec"] for r in logs if r["label"] == lab and r["cond"] == "manual"]
        b = [r["sec"] for r in logs if r["label"] == lab and r["cond"] == "ai"]
        L.append(f"| {lab} | {_m(a)} | {_m(b)} |")
    ai = [r for r in logs if r["cond"] == "ai"]
    L += ["", "## 2. 초안 수정 비율 (AI 사용 조건)", "",
          "수정 비율 = 1 − 초안과 최종 제출본의 글자 유사도 (0이면 그대로 제출, 클수록 많이 고침)", "",
          "| 초안 유형 | 건수 | 평균 수정 비율 |", "|---|---|---|"]
    for lab in ("정확", "부분", "오류"):
        xs = [r["edit_ratio"] for r in ai if r["label"] == lab]
        L.append(f"| {lab} | {len(xs)} | {st.mean(xs):.1%} |" if xs else f"| {lab} | 0 | - |")
    L += ["", "## 3. 초안 오류 발견률", "",
          "초안에 일부러 남겨 둔 틀린 표현이 최종 제출본에서 고쳐졌는지(자동 확인)", "",
          "| 초안 유형 | 건수 | 고침 | 놓침 | 발견률 |", "|---|---|---|---|---|"]
    for lab in ("부분", "오류"):
        xs = [r for r in ai if r["label"] == lab]
        fixed = sum(not r["wrong_left"] for r in xs)
        L.append(f"| {lab} | {len(xs)} | {fixed} | {len(xs) - fixed} | {fixed / len(xs):.0%} |" if xs else f"| {lab} | 0 | - | - | - |")
    L += ["", "## 4. 만족도 (5점 척도)", "", "| 문항 | 평균 | 응답 |", "|---|---|---|"]
    for i, q in enumerate(SURVEY_ITEMS):
        xs = [s["scores"][i] for s in surveys]
        L.append(f"| {q} | {_m(xs)} | {len(xs)} |")
    L += ["", "### 자유 의견", ""]
    for s in surveys:
        L.append(f"- 참가자 {s['pid']} ({s['career']}) — 도움된 점: {s['good'] or '-'} / 불편한 점: {s['bad'] or '-'}")
    L += ["", "## 5. 참고", "",
          "- 이슈 조기 감지 기능은 선택 범위로 구현하지 않아 기획서 지표 중 '이슈 알림 유용성'은 측정하지 않음",
          "- 회신문 품질은 별도 채점하지 않음(검수량 500건 한도 유지). 대신 오류 발견률로 검토 품질을 확인", ""]
    out = ROOT / "reports" / "week6_user_test.md"
    out.write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    {"build": build, "report": report}[sys.argv[1] if len(sys.argv) > 1 else "report"]()
