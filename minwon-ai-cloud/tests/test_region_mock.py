"""지역 선택 기능 점검(Ollama 없이). 실행: python tests/test_region_mock.py"""
import sys
from pathlib import Path

import numpy as np
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rag.ollama_client as oc  # noqa: E402
from rag.agency import EDU, SIGUNGU, reply_name  # noqa: E402

assert reply_name(SIGUNGU, "경기도 수원시") == "수원시청"
assert reply_name(SIGUNGU, "서울특별시 강동구") == "강동구청"
assert reply_name(EDU, "부산광역시 해운대구") == "부산광역시교육청"
assert reply_name(SIGUNGU, None) == "○○시(군·구)청"

rng = np.random.default_rng(0)
oc.embed = lambda texts, model=None: rng.normal(size=(len(texts), 1024)).tolist()
from rag.pipeline import is_boiler, split_sentences  # noqa: E402


def fake_generate(prompt, **kw):
    ans = prompt.split("[근거]")[-1].split("답변: ")[1].split("\n관련 법령")[0]
    return [x for x in split_sentences(ans) if not is_boiler(x)][0] + " [1]"


oc.generate = fake_generate
oc.available = lambda timeout=1.5: True  # Ollama 연결된 것으로 가정
at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=300)
at.run()
assert not at.exception, at.exception
sido = [s for s in at.selectbox if s.label == "시·도"][0]
sido_name = sido.options[0]
sido.set_value(sido_name).run()
sgg = [s for s in at.selectbox if s.label == "시·군·구"][0]
sgg_name = sgg.options[0]
sgg.set_value(sgg_name).run()
[s for s in at.selectbox if s.label == "검색할 기관"][0].set_value("시·군·구청 (거주지 관할)").run()
at.text_area[0].set_value("밤마다 윗집 소음이 심해요. 어디에 신고하나요?").run()
[b for b in at.button if b.label == '분석하기'][0].click().run()
assert not at.exception, at.exception
cap = [c.value for c in at.caption if "검색 범위" in c.value][0]
print("지역:", sido_name, sgg_name, "|", cap)
assert "📍" in cap
[b for b in at.button if b.label == "초안 생성"][0].click().run()
assert not at.exception, at.exception
reply = [m.value for m in at.markdown if "안녕하십니까" in m.value]
want = sgg_name.split()[-1] + "청"
print("회신문 첫 줄:", reply[0].split("<div")[-1][:80] if reply else None)
assert reply and want in reply[0], f"회신문에 {want} 없음"
print("\n[통과] 지역 선택 → 지역 우선 검색 표시 → 회신문 실제 기관명")
