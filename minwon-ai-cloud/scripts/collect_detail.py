"""본문(질문·답변·담당부서·근거법령) 수집.  상세 조회 = PolicyQnaItem(faqNo + dutySctnNm).

일일 호출 한도 때문에 전체가 아니라 '상위 기관별 최대 N건'을 골라 받는다. 중단 후 다시 실행하면 이어서 받는다.
실행 예:  python scripts/collect_detail.py --top-k 15 --per-agency 400
"""
import argparse
import html
import json
import re
from collections import Counter, defaultdict

from datagokr import ROOT, call

RAW = ROOT / "data" / "raw"
LIST_FILE = RAW / "qna_list.jsonl"
OUT = RAW / "qna_detail.jsonl"


def clean_html(s):
    s = html.unescape(html.unescape(str(s or "")))
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s).replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", s)).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top-k", type=int, default=15)
    ap.add_argument("--per-agency", type=int, default=400)
    ap.add_argument("--max-calls", type=int, default=8000)
    ap.add_argument("--kind", choices=["top", "sigungu"], default="top",
                    help="top: 건수 상위 기관 / sigungu: 시·군·구 전체")
    args = ap.parse_args()

    rows = [json.loads(l) for l in LIST_FILE.open(encoding="utf-8")]
    if args.kind == "sigungu":
        import sys
        sys.path.insert(0, str(ROOT))
        from rag.agency import SIGUNGU, agency_group
        top = sorted({r["ancName"] for r in rows if agency_group(r["ancName"]) == SIGUNGU})
        args.per_agency = 10 ** 6
    else:
        top = [a for a, _ in Counter(r["ancName"] for r in rows).most_common(args.top_k)]
    done = set()
    if OUT.exists():
        for l in OUT.open(encoding="utf-8"):
            try:
                done.add(json.loads(l)["faqNo"])
            except ValueError:
                pass
    per = defaultdict(int)
    for r in rows:
        if str(r["faqNo"]) in done:
            per[r["ancName"]] += 1
    # 최신순으로 기관별 N건 선택
    targets = []
    for r in sorted(rows, key=lambda x: str(x.get("regDate")), reverse=True):
        a = r["ancName"]
        if a in top and str(r["faqNo"]) not in done and per[a] < args.per_agency:
            targets.append(r); per[a] += 1
    print(f"대상 {len(top)}개 기관, 이번에 받을 본문 {len(targets)}건 (이미 받은 {len(done)}건)", flush=True)

    calls = 0
    with OUT.open("a", encoding="utf-8") as out:
        for i, r in enumerate(targets, 1):
            if calls >= args.max_calls:
                print("일일 호출 한도 보호로 중단. 내일 같은 명령으로 이어서 실행하세요.", flush=True)
                break
            try:
                res = call("PolicyQnaItem", {"faqNo": r["faqNo"], "dutySctnNm": r["dutySctnNm"]}, retries=2)
            except RuntimeError as e:
                print("실패:", r["faqNo"], e, flush=True); continue
            calls += 1
            d = res.get("resultData") or {}
            if not d:
                continue
            out.write(json.dumps({
                "faqNo": str(r["faqNo"]), "title": d.get("qnaTitl") or r.get("title"),
                "question": clean_html(d.get("qstnCntnCl")), "answer": clean_html(d.get("ansCntnCl")),
                "ancName": d.get("ancName"), "ancCode": d.get("ancCode"),
                "deptName": d.get("deptName"), "deptCode": d.get("deptCode"),
                "laws": [x.get("lwrdNm") for x in (d.get("lawList") or []) if x.get("lwrdNm") and x.get("lwrdNm") != "기타"],
                "regDate": d.get("regDate"), "dutySctnNm": r["dutySctnNm"],
            }, ensure_ascii=False) + "\n")
            out.flush()
            if i % 200 == 0:
                print(f"  {i}/{len(targets)}", flush=True)
    print(f"완료: 호출 {calls}회 -> {OUT}", flush=True)


if __name__ == "__main__":
    main()
