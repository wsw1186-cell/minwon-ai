"""6주차 사용자 테스트 화면: 참가자 번호 입력 → 민원 6건(직접 작성 3 · AI 초안 3) → 설문. 결과는 logs/에 자동 저장."""
import json
import sys
import time
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rag.user_test import SURVEY_ITEMS, TASKS, log_survey, log_task, plan_for  # noqa: E402
from style import header, nav  # noqa: E402

st.set_page_config(page_title="사용자 테스트 · 민원도우미 AI", page_icon="🧪", layout="wide")
tasks = json.loads(TASKS.read_text(encoding="utf-8"))
S = st.session_state
S.setdefault("ut_step", "intro")

nav()
header()
st.title("🧪 민원 회신 작성 테스트")

# ---------------- 시작 ----------------
if S.ut_step == "intro":
    st.markdown("""
여러분은 민원 담당 공무원입니다. 민원 **6건**에 회신문을 작성해 주세요.

- 3건은 **과거 비슷한 민원 답변만 참고해 직접** 작성하고, 3건은 **AI가 쓴 초안을 검토·수정**해서 제출합니다.
- AI 초안에는 **틀린 내용이 있을 수 있습니다.** 과거 답변과 비교해 틀린 곳은 고쳐 주세요.
- 시간은 자동으로 잽니다. 평소 업무처럼 정확하게 작성해 주세요. 전체 약 30분.
""")
    pid = st.number_input("참가자 번호 (진행자가 알려 준 번호)", 1, 99, 1)
    career = st.radio("공공기관 근무·인턴 경험", ["있음", "없음"], horizontal=True, index=1)
    if st.button("테스트 시작", type="primary"):
        S.ut_pid, S.ut_career, S.ut_plan, S.ut_i, S.ut_step = int(pid), career, plan_for(int(pid)), 0, "task"
        st.rerun()
    st.stop()

# ---------------- 과제 ----------------
if S.ut_step == "task":
    qid, cond = S.ut_plan[S.ut_i]
    t = tasks[str(qid)]
    S.setdefault(f"ut_start_{S.ut_i}", time.time())  # 화면에 처음 뜬 시각부터 측정
    st.progress((S.ut_i) / len(S.ut_plan), text=f"{S.ut_i + 1} / {len(S.ut_plan)}건")
    st.subheader(("🤖 AI 초안 검토·수정" if cond == "ai" else "✍️ 직접 작성") + f"  —  {t['agency']}")
    with st.container(border=True):
        st.markdown(f"**민원 내용**\n\n{t['query']}")

    left, right = st.columns([1, 1])
    with left:
        st.markdown("**참고: 비슷한 과거 민원 답변**")
        for n, h in enumerate(t["hits"], 1):
            with st.expander(f"[{n}] {h['title']}  —  {h['agency']}"):
                st.write(h["answer"])
                if h["laws"]:
                    st.caption("관련 법령: " + " · ".join(h["laws"][:5]))
        if cond == "ai":
            with st.expander("🔎 초안 문장별 근거"):
                for e in t["evidence"]:
                    st.markdown(f"- {e['sentence']}  \n  ↳ 근거 [{e['rank']}] \"{e['text'][:120]}\"")
    with right:
        start = t["draft"] if cond == "ai" else f"안녕하십니까. {t['agency']}입니다.\n\n"
        final = st.text_area("회신문 (수정 후 제출)", value=start, height=460, key=f"ut_text_{S.ut_i}")
        if cond == "ai":
            st.caption("AI가 과거 답변을 바탕으로 쓴 초안입니다. 왼쪽 과거 답변과 비교해 틀리거나 빠진 내용을 고쳐 주세요.")
        ok = len(final.strip()) - len(start.strip()) >= 20 if cond == "manual" else len(final.strip()) >= 30
        if st.button("제출하고 다음으로", type="primary", disabled=not ok):
            log_task(S.ut_pid, t, cond, time.time() - S[f"ut_start_{S.ut_i}"], final)
            S.ut_i += 1
            if S.ut_i >= len(S.ut_plan):
                S.ut_step = "survey"
            st.rerun()
        if not ok:
            st.caption("회신 내용을 작성해야 제출할 수 있어요.")
    st.stop()

# ---------------- 설문 ----------------
if S.ut_step == "survey":
    st.subheader("마지막으로 설문에 답해 주세요")
    st.caption("1 = 전혀 아니다 · 3 = 보통 · 5 = 매우 그렇다")
    scores = [st.radio(q, [1, 2, 3, 4, 5], index=2, horizontal=True, key=f"ut_q{i}") for i, q in enumerate(SURVEY_ITEMS)]
    good = st.text_area("가장 도움이 된 점")
    bad = st.text_area("불편했거나 고쳤으면 하는 점")
    if st.button("설문 제출", type="primary"):
        log_survey(S.ut_pid, scores, good.strip(), bad.strip(), S.ut_career)
        S.ut_step = "done"
        st.rerun()
    st.stop()

st.success("테스트가 끝났습니다. 참여해 주셔서 감사합니다! 🙏")
st.caption("다음 참가자를 위해 진행자가 아래 버튼을 눌러 주세요.")
if st.button("처음으로 (다음 참가자)"):
    for k in [k for k in S if k.startswith("ut_")]:
        del S[k]
    st.rerun()
