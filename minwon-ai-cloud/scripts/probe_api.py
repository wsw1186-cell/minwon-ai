"""1단계: API가 실제로 응답하는지, 응답 구조와 상세(본문) 조회가 가능한지 확인한다.

실행:  python scripts/probe_api.py
"""
import json

from datagokr import ITEM_OP_CANDIDATES, LIST_OP, call, find_records, find_value

print("=== 목록 조회 테스트 ===")
res = call(LIST_OP, {"firstIndex": 1, "recordCountPerPage": 5, "type": 1})
print(json.dumps(res, ensure_ascii=False, indent=2)[:2000])
recs = find_records(res)
print(f"\n결과코드={find_value(res, 'resultCode')}  전체건수={find_value(res, 'resultCount')}  이번 응답 레코드={len(recs)}")
if not recs:
    raise SystemExit("레코드를 찾지 못했습니다. 위 응답 원문(인증키 오류 등)을 확인하세요.")

faq = recs[0]["faqNo"]
print(f"\n=== 상세(본문) 조회 테스트: faqNo={faq} ===")
for op in ITEM_OP_CANDIDATES:
    try:
        r = call(op, {"faqNo": faq}, retries=1)
        txt = json.dumps(r, ensure_ascii=False)
        ok = "faqNo" in txt or "content" in txt.lower() or "answer" in txt.lower()
        print(f"[{op}] {'응답 있음' if ok else '응답 형식 불명'}: {txt[:600]}")
    except Exception as e:  # noqa: BLE001
        print(f"[{op}] 실패: {e}")
print("\n상세 조회가 되는 오퍼레이션 이름과 본문 필드명을 알려주시면 수집 스크립트에 반영합니다.")
