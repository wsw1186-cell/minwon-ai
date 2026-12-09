"""온라인 시연판 조건 점검: Ollama가 없을 때 앱이 멈추지 않고 키워드 검색으로 동작하며 초안 생성은 안내만 표시.
실행: python tests/test_cloud_mode.py"""
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rag.ollama_client as oc  # noqa: E402

oc.available = lambda timeout=1.5: False  # Ollama 미연결 상태 재현

at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=300)
at.run()
assert not at.exception, at.exception
assert any("온라인 시연판" in i.value for i in at.info), "시연판 안내 없음"
[s for s in at.selectbox if s.label == "시·도"][0].set_value("서울특별시").run()
sgg = [s for s in at.selectbox if s.label == "시·군·구"][0]
sgg.set_value(sgg.options[0]).run()
[b for b in at.button if b.label == "층간소음"][0].click().run()
[b for b in at.button if b.label == "분석하기"][0].click().run()
assert not at.exception, at.exception
titles = [e.label for e in at.expander]
print("유사 사례:", [t[:30] for t in titles[:3]])
assert any("소음" in t for t in titles[:3]), "키워드 검색 상위에 소음 사례 없음"
assert any("로컬 AI 모델" in i.value for i in at.info), "초안 탭 안내 없음"
assert not [b for b in at.button if b.label == "초안 생성"], "Ollama 없이 초안 버튼이 보이면 안 됨"
print("\n[통과] Ollama 없음 → 키워드 검색 전환 · 추천·유사 사례 정상 · 초안 생성 비활성 안내")
