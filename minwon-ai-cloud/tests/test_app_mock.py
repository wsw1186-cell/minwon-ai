"""Ollama 없이 Streamlit 화면 전체 흐름(예시 선택 → 분석 → 초안 생성)을 자동으로 점검한다.
실행: python tests/test_app_mock.py
"""
import sys
from pathlib import Path

import numpy as np
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rag.ollama_client as oc  # noqa: E402

rng = np.random.default_rng(0)
oc.embed = lambda texts, model=None: rng.normal(size=(len(texts), 1024)).tolist()
from rag.pipeline import is_boiler, split_sentences  # noqa: E402


def fake_generate(prompt, **kw):
    ans = prompt.split("[근거]")[-1].split("답변: ")[1].split("\n관련 법령")[0]
    good = [x for x in split_sentences(ans) if not is_boiler(x)][0]
    return good + " [1] 다음 주까지 현장에 CCTV를 설치하겠습니다."


oc.generate = fake_generate
oc.available = lambda timeout=1.5: True  # Ollama 연결된 것으로 가정

at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=300)
at.run()
assert not at.exception, at.exception
[b for b in at.button if b.label == '급식 알레르기'][0].click().run()  # 예시 민원
assert "급식" in at.text_area[0].value
assert [b for b in at.button if b.label == "분석하기"][0].disabled, "지역 미선택인데 분석 가능"
sido = [x for x in at.selectbox if x.label == "시·도"][0]
sido.set_value(sido.options[0]).run()
sgg = [x for x in at.selectbox if x.label == "시·군·구"][0]
sgg.set_value(sgg.options[0]).run()
assert not [b for b in at.button if b.label == "분석하기"][0].disabled
[b for b in at.button if b.label == '분석하기'][0].click().run()                    # 분석하기
assert not at.exception, at.exception
assert len(at.expander) >= 3, "유사 사례 표시 안 됨"
print("기관 추천:", [p.text for p in at.get("progress")][:3])
draft_btn = [b for b in at.button if b.label == "초안 생성"][0]
draft_btn.click().run()
assert not at.exception, at.exception
succ = [x.value for x in at.success]
print("성공:", succ); print("펼침:", [e.label for e in at.expander][-3:])
assert succ and any("제외한 문장 1개" in e.label for e in at.expander), "근거 문장 채택/환각 문장 제외 실패"
print("\n[통과] 화면 로드 → 예시 선택 → 분석(기관·부서 추천, 유사 사례) → 초안 생성·출처 점검 정상")
