"""민원도우미 AI - Streamlit 화면.  실행: streamlit run app/streamlit_app.py"""
import html
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from rag.pipeline import MinwonAssistant, dept_from_hits, draft_answer  # noqa: E402
from style import footer, header, nav, section, steps  # noqa: E402

st.set_page_config(page_title="민원도우미 AI", page_icon="🏛️", layout="wide")


@st.cache_resource(show_spinner="모델과 검색 색인을 준비하는 중… (처음 한 번, 수십 초)")
def load_assistant():
    return MinwonAssistant()


assistant = load_assistant()
AGENCIES = sorted({d["group"] for d in assistant.retriever.docs}, key=lambda g: ("관할" not in g, g))
REGIONS = {}  # 시·도 → [시·군·구] (데이터가 있는 지자체만)
for _name in sorted({d["agency"] for d in assistant.retriever.docs if d["group"].startswith("시·군·구")}):
    REGIONS.setdefault(_name.split()[0], []).append(_name)
EXAMPLES = {
    "급식 알레르기": "아이 학교 급식에 알레르기 유발 식품이 들어가는지 미리 알 수 있는 방법이 있나요?",
    "해외직구 성분": "해외 직구로 다이어트 보조제를 사려는데 국내 반입이 금지된 성분인지 어떻게 확인하나요?",
    "학교폭력 절차": "학교폭력 신고를 하면 심의위원회는 언제 열리고 어떤 절차로 진행되나요?",
    "층간소음": "밤마다 윗집 소음이 심해서 잠을 못 자요. 어디에 신고하고 어떤 도움을 받을 수 있나요?",
    "불법 주정차": "아파트 앞 불법 주정차가 심해서 아이들 통학이 위험합니다. 단속해 주세요.",
}


def _use_example(text):
    st.session_state["query"] = text  # 위젯 생성 전에 실행되도록 콜백으로 설정


# ---------------- 사이드바: 메뉴 · 담당자 설정 ----------------
nav()
st.sidebar.markdown("### ⚙️ 담당자 설정")
agency_opt = st.sidebar.selectbox("검색할 기관", ["자동 추천"] + AGENCIES)
k = st.sidebar.slider("참고할 유사 사례 수", 3, 8, 5)
LLM_OK = assistant.llm_ok
use_llm = st.sidebar.checkbox("로컬 LLM으로 답변 초안 생성", value=LLM_OK, disabled=not LLM_OK,
                              help="Ollama의 EXAONE 3.5 2.4B를 PC에서 실행합니다 (약 10~30초).")
st.sidebar.caption("검색 방식: " + ("의미 검색(bge-m3 임베딩)" if LLM_OK else "키워드 검색(BM25) — Ollama 미연결"))

# ---------------- 머리글 · 안내 ----------------
header()
st.markdown("""
<div class="mw-hero">
  <h1>민원, 신청하기 전에 미리 확인하세요</h1>
  <p>{lead}</p>
  <div class="mw-stats">
    <div class="mw-stat"><b>14,655</b>건 과거 민원 답변</div>
    <div class="mw-stat"><b>139</b>개 시·군·구 사례</div>
    <div class="mw-stat">{feat}</div>
    <div class="mw-stat"><b>{mode}</b></div>
  </div>
</div>""".replace("{feat}", "<b>문장별</b> 근거 확인" if LLM_OK else "<b>지역별</b> 사례 우선").replace("{mode}", "로컬 실행 · 외부 전송 없음" if LLM_OK else "온라인 시연판 · 키워드 검색").replace(
    "{lead}", "민원 내용을 적으면 처리 기관과 담당 부서를 추천하고, 비슷한 과거 민원의 공식 답변을 찾아 근거가 확인된 답변 초안을 만들어 드립니다."
    if LLM_OK else "민원 내용을 적으면 처리 기관과 담당 부서를 추천하고, 비슷한 과거 민원의 공식 답변을 찾아 드립니다. "
    "(근거 검증 답변 초안은 PC 로컬 실행판에서 제공)"), unsafe_allow_html=True)
if not LLM_OK:
    st.info("온라인 시연판입니다. 서버에 로컬 AI 모델(Ollama)이 없어 **키워드 검색**으로 동작하며, **답변 초안 생성은 로컬 실행에서만** 가능합니다. "
            "처리 기관·부서 추천, 지역별 유사 사례 검색은 그대로 사용할 수 있어요.")

res = st.session_state.get("result")

# ---------------- 입력 ----------------
with st.container(border=True):
    sido_now, sgg_now = st.session_state.get("sido"), st.session_state.get("sgg")
    steps(3 if res else (2 if sido_now and sgg_now else 1))
    section("1. 거주 지역 선택 (필수)", "거주 지역의 과거 사례를 먼저 참고하고, 회신문에 실제 기관명(예: 수원시청)이 들어가요.")
    rc1, rc2 = st.columns(2)
    sido = rc1.selectbox("시·도", sorted(REGIONS), index=None, placeholder="시·도를 선택하세요", key="sido")
    sgg = rc2.selectbox("시·군·구", [n.split(" ", 1)[1] for n in REGIONS[sido]] if sido else [], index=None,
                        placeholder="시·군·구를 선택하세요" if sido else "시·도를 먼저 선택하세요", disabled=not sido, key="sgg")
    region = f"{sido} {sgg}" if sido and sgg else None

    section("2. 민원 내용 작성", "언제·어디서·무엇이 문제인지, 원하는 조치가 무엇인지 적어 주세요.")
    st.markdown('<div class="mw-note">자주 묻는 민원</div>', unsafe_allow_html=True)
    ex_cols = st.columns(len(EXAMPLES))
    for col, (name, text) in zip(ex_cols, EXAMPLES.items()):
        col.button(name, key=f"ex_{name}", on_click=_use_example, args=(text,), use_container_width=True)
    query = st.text_area("민원 내용", label_visibility="collapsed", key="query", height=130,
                         placeholder="예) 아파트 앞 불법 주정차가 심해서 아이들 통학이 위험합니다. 단속해 주세요.")
    b1, b2 = st.columns([1, 4])
    run = b1.button("분석하기", type="primary", disabled=not (query.strip() and region), use_container_width=True)
    if not region:
        b2.caption("⚠️ 거주 지역(시·도, 시·군·구)을 선택해야 분석할 수 있어요.")
    elif not query.strip():
        b2.caption("민원 내용을 입력하거나 '자주 묻는 민원'을 눌러 보세요.")

if run:
    agencies, depts = assistant.classify(query)
    if agency_opt != "자동 추천":
        target = agency_opt
    else:
        target = agencies[0][0] if agencies[0][1] >= 0.5 else None
    hits = assistant.search(query, k=k, agency=target, region=region)
    st.session_state["result"] = res = {"query": query, "agencies": agencies, "depts": depts, "target": target,
                                        "hits": hits, "region": region, "draft": None}
    st.rerun()  # 단계 표시를 '결과 확인'으로 갱신

if not res:
    footer()
    st.stop()

# ---------------- 결과 ----------------
section("3. 분석 결과", f"접수 예정 민원: {html.escape(res['query'][:80])}{'…' if len(res['query']) > 80 else ''}")
top_agency = res["target"] or res["agencies"][0][0]
n_local = sum(h.get("local", False) for h in res["hits"])
scope = f"검색 범위: {res['target'] or '전체 기관'}"
if res.get("region"):
    scope += f"  ·  📍 {res['region']} 사례 {n_local}건 우선" if n_local else f"  ·  📍 {res['region']}에는 관련도 높은 사례가 없어 전국 사례를 보여줘요"

tab1, tab2, tab3 = st.tabs(["🏢 처리 기관 · 담당 부서", f"📚 유사 사례 {len(res['hits'])}건", "📨 답변 초안"])

with tab1:
    c1, c2 = st.columns(2)
    with c1.container(border=True):
        st.markdown("**처리 기관 유형 (상위 3)**")
        for name, p in res["agencies"]:
            st.progress(p, text=f"{name}  ·  {p:.0%}")
        if res["agencies"][0][1] < 0.5 and not res["target"]:
            st.warning("민원 내용만으로는 기관 유형이 뚜렷하지 않아요. 전체 기관에서 사례를 찾았으니 담당자 확인이 필요합니다.")
    with c2.container(border=True):
        if top_agency in res["depts"]:
            st.markdown(f"**{top_agency} 담당 국 (상위 3)**" + ("  \n서울특별시교육청 조직 기준" if "교육청" in top_agency else ""))
            for name, p in res["depts"][top_agency]:
                st.progress(p, text=f"{name}  ·  {p:.0%}")
            if res["depts"][top_agency][0][1] < 0.5:
                st.warning("신뢰도가 낮아요. 담당자 확인이 필요합니다.")
        else:
            votes = dept_from_hits(res["hits"], agency=top_agency)
            st.markdown(f"**{top_agency} 담당 부서 (유사 사례 기반)**")
            if votes:
                for name, p, n in votes:
                    st.progress(p, text=f"{name}  ·  {p:.0%}  (근거 사례 {n}건)")
                if votes[0][2] < 2:
                    st.warning("1순위 부서를 뒷받침하는 사례가 1건뿐이라 신뢰도가 낮아요. '유사 사례' 탭에서 내용이 맞는지 확인해 주세요.")
                st.caption("비슷한 과거 민원을 처리한 부서를 순위 가중으로 집계했어요. 기관·지역마다 국 이름이 달라 '과' 단위로 모았어요.")
            else:
                st.caption("검색된 유사 사례 중 이 기관의 사례가 없어 부서를 추천할 수 없어요.")
    st.caption(scope)

with tab2:
    st.caption(scope)
    for i, h in enumerate(res["hits"], 1):
        pin = "📍 " if h.get("local") else ""
        with st.expander(f"{pin}[{i}] {h['title']}  —  {h['agency']}", expanded=(i == 1)):
            st.markdown(f'<span class="mw-tag gray">담당</span>{html.escape(h["dept"] or "-")}', unsafe_allow_html=True)
            if h["question"]:
                st.markdown(f"**질문** {h['question'][:300]}")
            st.markdown("**답변**")
            st.write(h["answer"])
            if h["laws"]:
                st.markdown(" ".join(f'<span class="mw-tag blue">{html.escape(x)}</span>' for x in h["laws"][:5]),
                            unsafe_allow_html=True)

with tab3:
    if not LLM_OK:
        st.info("답변 초안은 PC에서 로컬 AI 모델(Ollama · EXAONE 3.5)을 실행할 때만 만들 수 있어요. "
                "온라인 시연판에서는 '유사 사례' 탭의 과거 공식 답변을 참고해 주세요.")
        st.caption("초안이 만들어지는 방식: 같은 주제의 과거 답변만 근거로 골라 → 로컬 LLM이 작성 → 문장마다 근거와 대조해 확인된 문장만 공문체 회신문으로 조립")
    elif not use_llm:
        st.caption("사이드바에서 '로컬 LLM으로 답변 초안 생성'을 켜면 초안을 만들어요.")
    else:
        if res["draft"] is None:
            st.markdown('<div class="mw-note">과거 답변·법령과 문장 단위로 대조해, 근거가 확인된 문장만으로 회신문을 만들어요. (약 10~30초)</div>',
                        unsafe_allow_html=True)
            if st.button("초안 생성", type="primary"):
                with st.spinner("로컬 LLM이 근거를 바탕으로 초안을 작성하는 중…"):
                    try:
                        res["focus"] = assistant.focus(res["hits"])  # 1순위 사례와 같은 주제의 사례만 근거로 사용
                        res["draft"] = draft_answer(res["query"], res["focus"], top_agency, region=res.get("region"))
                    except Exception as e:  # noqa: BLE001
                        st.error(f"초안 생성 실패: Ollama가 실행 중인지 확인하세요. ({e})")
        if res["draft"]:
            final, kept, dropped, raw = res["draft"]
            if final is None:
                st.warning("검색된 근거로 확인되는 내용이 없어 초안을 만들지 않았어요. 유사 사례를 직접 참고해 주세요.")
            else:
                st.markdown('<span class="mw-tag green">근거 확인 완료</span><span class="mw-tag gray">AI 작성 · 담당자 검토 필요</span>',
                            unsafe_allow_html=True)
                st.markdown(f'<div class="mw-letter">{html.escape(final)}</div>', unsafe_allow_html=True)
                st.success(f"검토 결과 {len(kept)}문장 모두 과거 답변·법령 근거와 연결되어 있어요. 인사말·맺음말은 고정 문구입니다.")
                with st.expander("🔎 담당자 검토용: 문장별 근거 확인"):
                    for kk in kept:
                        st.markdown(f"- {kk['clean']}  \n  ↳ 근거 [{res['focus'][kk['source'] - 1]['rank']}] \"{kk['evidence'][:120]}\" (유사도 {kk['score']:.2f})")
                st.text_area("수정 후 회신용 (복사해서 사용)", value=final, height=320)
            if dropped:
                with st.expander(f"⚠️ 근거가 확인되지 않아 제외한 문장 {len(dropped)}개"):
                    st.caption("AI가 근거에 없는 내용을 만들었을 가능성이 있어 초안에서 뺐어요. 사실이라면 담당자가 직접 확인 후 추가하세요.")
                    for d in dropped:
                        st.markdown(f"- ~~{d}~~")

footer()
