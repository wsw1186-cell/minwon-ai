"""사용자 테스트 화면 점검(Ollama 불필요): 참가자 1 → 6건 제출 → 설문 → 집계. 실제 기록을 건드리지 않도록 임시 로그 사용."""
import sys
import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import rag.user_test as ut  # noqa: E402

tmp = Path(tempfile.mkdtemp())
ut.LOG, ut.SURVEY = tmp / "t.jsonl", tmp / "s.jsonl"

at = AppTest.from_file(str(ROOT / "app" / "pages" / "1_사용자_테스트.py"), default_timeout=60)
at.run()
assert not at.exception, at.exception
at.button[0].click().run()  # 테스트 시작 (참가자 1)
for i, (qid, cond) in enumerate(ut.plan_for(1)):
    assert not at.exception, at.exception
    ta = at.text_area[0]
    if cond == "manual":
        ta.set_value(ta.value + "검토 결과 관련 법령에 따라 처리됩니다. 추가 확인이 필요합니다.").run()
    else:  # Q6은 틀린 문장을 고치고, 나머지는 그대로 제출
        ta.set_value(ta.value.replace("가맹점사업자는 반드시 가맹본부와", "가맹본부는 반드시")).run()
    [b for b in at.button if b.label == "제출하고 다음으로"][0].click().run()
assert not at.exception, at.exception
[b for b in at.button if b.label == "설문 제출"][0].click().run()
assert any("끝났습니다" in s.value for s in at.success)
logs = ut._load(ut.LOG)
assert len(logs) == 6 and {r["cond"] for r in logs} == {"manual", "ai"}
ai33 = [r for r in logs if r["qid"] == 33]
print("기록:", [(r["qid"], r["cond"], r.get("edit_ratio"), r.get("wrong_left")) for r in logs])
ut.ROOT = tmp; (tmp / "reports").mkdir()
ut.report()
print("\n[통과] 시작 → 6건 제출(시간·수정비율·오류 잔존 기록) → 설문 → 집계")
