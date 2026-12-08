"""민원 포털 형태의 화면 스타일과 공통 머리글·바닥글 (교육용 시연 서비스 — 실제 기관 사이트를 흉내 내지 않도록 자체 브랜드만 사용)."""
import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stTextArea textarea, .stSelectbox, button { font-family: 'Noto Sans KR', sans-serif !important; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 0.6rem !important; max-width: 1180px; }

/* 상단 서비스 바 */
.mw-top { background:#0B2E59; color:#fff; border-radius:0 0 14px 14px; padding:14px 26px; display:flex; align-items:center; justify-content:space-between; margin:-0.6rem 0 0 0; }
.mw-brand { display:flex; align-items:center; gap:12px; }
.mw-logo { width:38px; height:38px; border-radius:10px; background:linear-gradient(135deg,#2E8BEF,#0B5CAD); display:flex; align-items:center; justify-content:center; font-weight:800; font-size:18px; }
.mw-name { font-size:20px; font-weight:800; letter-spacing:-0.3px; }
.mw-sub { font-size:12px; opacity:.75; }
.mw-badge { font-size:12px; border:1px solid rgba(255,255,255,.35); border-radius:999px; padding:5px 12px; opacity:.9; }

/* 히어로 */
.mw-hero { background:linear-gradient(120deg,#0B5CAD 0%,#1673D1 60%,#3A93E6 100%); color:#fff; border-radius:16px; padding:30px 34px; margin:18px 0 8px; }
.mw-hero h1 { color:#fff; font-size:28px; font-weight:800; margin:0 0 6px; letter-spacing:-0.5px; }
.mw-hero p { margin:0; opacity:.92; font-size:15px; }
.mw-stats { display:flex; gap:10px; flex-wrap:wrap; margin-top:18px; }
.mw-stat { background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.25); border-radius:12px; padding:8px 14px; font-size:13px; }
.mw-stat b { font-size:17px; margin-right:4px; }

/* 단계 표시 */
.mw-steps { display:flex; gap:8px; margin:16px 0 6px; }
.mw-step { flex:1; background:#fff; border:1px solid #DCE3EC; border-radius:12px; padding:10px 14px; color:#7A8696; font-size:14px; }
.mw-step .n { display:inline-flex; width:22px; height:22px; border-radius:50%; background:#E6ECF3; color:#7A8696; align-items:center; justify-content:center; font-size:12px; font-weight:700; margin-right:8px; }
.mw-step.on { border-color:#0B5CAD; color:#0B2E59; font-weight:700; box-shadow:0 2px 10px rgba(11,92,173,.12); }
.mw-step.on .n { background:#0B5CAD; color:#fff; }
.mw-step.done { color:#0B5CAD; }
.mw-step.done .n { background:#D6E7FA; color:#0B5CAD; }

/* 섹션 제목 */
.mw-sec { font-size:18px; font-weight:800; color:#0B2E59; margin:18px 0 8px; padding-left:10px; border-left:4px solid #0B5CAD; }
.mw-note { font-size:13px; color:#5B6776; }

/* 카드(테두리 컨테이너) */
[data-testid="stVerticalBlockBorderWrapper"] { background:#fff; border-radius:14px !important; border-color:#DCE3EC !important; }
div.stButton > button[kind="primary"] { background:#0B5CAD; border:0; border-radius:10px; font-weight:700; padding:0.55rem 1.4rem; }
div.stButton > button[kind="primary"]:hover { background:#094B8E; }
div.stButton > button[kind="secondary"] { border-radius:999px; border-color:#C9D5E3; color:#0B2E59; font-size:13px; }
[data-testid="stExpander"] { background:#fff; border-radius:12px; }
.stTabs [data-baseweb="tab-list"] { gap:6px; }
.stTabs [data-baseweb="tab"] { background:#fff; border:1px solid #DCE3EC; border-radius:10px 10px 0 0; padding:8px 16px; font-weight:600; }
.stTabs [aria-selected="true"] { background:#0B5CAD !important; color:#fff !important; }

/* 회신문 */
.mw-letter { background:#FCFDFE; border:1px solid #DCE3EC; border-top:4px solid #0B5CAD; border-radius:10px; padding:22px 26px; white-space:pre-wrap; line-height:1.9; font-size:15px; color:#1E2733; }
.mw-tag { display:inline-block; font-size:12px; font-weight:700; border-radius:6px; padding:2px 8px; margin-right:6px; }
.mw-tag.blue { background:#E3EEFB; color:#0B5CAD; }
.mw-tag.green { background:#E3F5EA; color:#1C7C45; }
.mw-tag.gray { background:#EEF1F5; color:#5B6776; }

/* 바닥글 */
.mw-foot { background:#1E2733; color:#AEB8C5; border-radius:14px; padding:20px 26px; margin-top:34px; font-size:12.5px; line-height:1.8; }
.mw-foot b { color:#fff; }
</style>
"""


def nav():
    """사이드바 메뉴: 기본 자동 목록(파일 이름 'streamlit app' 노출)을 끄고 한글 메뉴로 표시."""
    st.sidebar.markdown("### 📋 메뉴")
    try:
        st.sidebar.page_link("streamlit_app.py", label="민원 분석", icon="🏛️")
        st.sidebar.page_link("pages/1_사용자_테스트.py", label="사용자 테스트", icon="🧪")
    except Exception:  # noqa: BLE001  페이지 단독 실행(테스트 등)일 때는 메뉴 없이 진행
        pass
    st.sidebar.divider()


def header(active="민원 안내"):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f"""
<div class="mw-top">
  <div class="mw-brand"><div class="mw-logo">민</div>
    <div><div class="mw-name">민원도우미 AI</div><div class="mw-sub">공공데이터 기반 민원 안내 · 답변 초안 서비스</div></div></div>
  <div class="mw-badge">교육용 시연 서비스 · 실제 민원은 접수되지 않습니다</div>
</div>""", unsafe_allow_html=True)


def steps(current):
    names = ["거주 지역 선택", "민원 내용 작성", "결과 확인"]
    cells = []
    for i, n in enumerate(names, 1):
        cls = "on" if i == current else ("done" if i < current else "")
        mark = "✓" if i < current else str(i)
        cells.append(f'<div class="mw-step {cls}"><span class="n">{mark}</span>{n}</div>')
    st.markdown(f'<div class="mw-steps">{"".join(cells)}</div>', unsafe_allow_html=True)


def section(title, note=""):
    st.markdown(f'<div class="mw-sec">{title}</div>' + (f'<div class="mw-note">{note}</div>' if note else ""),
                unsafe_allow_html=True)


def footer():
    st.markdown("""
<div class="mw-foot">
  <b>민원도우미 AI</b> · 수업 프로젝트(1인 개발) 시연용 서비스이며, 실제 행정기관이 운영하는 사이트가 아닙니다. 입력한 민원은 어디에도 접수·전송되지 않습니다.<br>
  데이터: 국민권익위원회 민원정책 질의응답(공공데이터포털) 14,655건 · 모델: TF-IDF 분류, bge-m3 검색, EXAONE 3.5 2.4B 초안 (모두 PC에서 로컬 실행)<br>
  AI 초안은 과거 답변·법령과 문장 단위로 대조한 문장만 사용하지만 틀린 내용이 있을 수 있으므로 반드시 담당자 검토 후 사용하세요.
</div>""", unsafe_allow_html=True)
