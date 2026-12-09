"""본문(상세) 조회 파라미터 찾기.
PolicyQnaItem 은 '조회된 데이터가 없습니다(E03)'로 응답해 오퍼레이션 자체는 존재함 → 요청 변수 조합을 바꿔 시도.

실행:  python scripts/probe_detail.py
"""
import json

from datagokr import LIST_OP, call, find_records

recs = find_records(call(LIST_OP, {"firstIndex": 1, "recordCountPerPage": 3, "type": 1}))
r = recs[0]
faq, duty, anc = r["faqNo"], r["dutySctnNm"], r["ancCode"]
print("대상:", r)

combos = [
    {"faqNo": faq, "dutySctnNm": duty},
    {"faqNo": faq, "dutySctn": duty},
    {"faqNo": faq, "type": 1},
    {"faqNo": faq, "type": 3},
    {"faqNo": faq, "ancCode": anc},
    {"faqNo": faq, "dutySctnNm": duty, "ancCode": anc},
    {"qnaNo": faq},
    {"faqNo": "426849"},  # 문서 샘플 번호
    {"faqNo": "426849", "dutySctnNm": "tqapttn"},
]
for p in combos:
    try:
        res = call("PolicyQnaItem", p, retries=1)
        print(f"\n{p}\n -> {json.dumps(res, ensure_ascii=False)[:800]}")
    except Exception as e:  # noqa: BLE001
        print(f"\n{p}\n -> 실패: {e}")
