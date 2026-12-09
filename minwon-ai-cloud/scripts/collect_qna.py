"""2단계: 민원정책 질의응답 목록을 기간별로 나눠 수집한다 (중단 후 다시 실행하면 이어서 수집).

실행 예:
  python scripts/collect_qna.py --start 20240101 --end 20241231
  python scripts/collect_qna.py --start 20240101 --end 20241231 --item-op PolicyQnaItem   # 본문까지 수집
"""
import argparse
import json
from datetime import date, datetime, timedelta

from datagokr import LIST_OP, ROOT, call, find_records, find_value

RAW = ROOT / "data" / "raw"
LIST_FILE = RAW / "qna_list.jsonl"
DETAIL_FILE = RAW / "qna_detail.jsonl"
STATE_FILE = RAW / "collect_state.json"
FIELDS = ["faqNo", "title", "ancName", "ancCode", "regDate", "dutySctnNm"]


def month_windows(start: date, end: date):
    cur = start
    while cur <= end:
        nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
        yield cur, min(nxt - timedelta(days=1), end)
        cur = nxt


def load_jsonl_ids(path):
    ids = set()
    if path.exists():
        for line in path.open(encoding="utf-8"):
            try:
                ids.add(str(json.loads(line)["faqNo"]))
            except (ValueError, KeyError):
                pass
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True, help="yyyyMMdd")
    ap.add_argument("--end", required=True, help="yyyyMMdd")
    ap.add_argument("--type", default="3", help="1 민원, 2 정책, 3 민원+정책")
    ap.add_argument("--per-page", type=int, default=100)
    ap.add_argument("--item-op", default=None, help="상세 조회 오퍼레이션 이름 (probe_api.py로 확인)")
    ap.add_argument("--max-calls", type=int, default=9000, help="일일 트래픽(10,000건) 보호")
    args = ap.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {"done": []}
    seen = load_jsonl_ids(LIST_FILE)
    calls = 0
    s = datetime.strptime(args.start, "%Y%m%d").date()
    e = datetime.strptime(args.end, "%Y%m%d").date()

    with LIST_FILE.open("a", encoding="utf-8") as out:
        for ws, we in month_windows(s, e):
            tag = f"{ws:%Y%m%d}-{we:%Y%m%d}-t{args.type}"
            if tag in state["done"]:
                continue
            page, new = 1, 0
            while True:
                if calls >= args.max_calls:
                    print("일일 호출 한도 보호로 중단합니다. 내일 같은 명령으로 이어서 실행하세요.")
                    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
                    return
                res = call(LIST_OP, {"firstIndex": page, "recordCountPerPage": args.per_page,
                                     "type": args.type, "regFrom": f"{ws:%Y%m%d}", "regTo": f"{we:%Y%m%d}"})
                calls += 1
                recs = find_records(res)
                for r in recs:
                    fid = str(r.get("faqNo"))
                    if fid in seen:
                        continue
                    seen.add(fid)
                    out.write(json.dumps({k: r.get(k) for k in FIELDS}, ensure_ascii=False) + "\n")
                    new += 1
                total = int(find_value(res, "resultCount") or 0)
                if not recs or page * args.per_page >= total:
                    break
                page += 1
            state["done"].append(tag)
            STATE_FILE.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            print(f"{tag}: 신규 {new}건 (누적 {len(seen)}건, 호출 {calls}회)")

    if args.item_op:
        done = load_jsonl_ids(DETAIL_FILE)
        with DETAIL_FILE.open("a", encoding="utf-8") as out:
            for fid in sorted(seen - done):
                if calls >= args.max_calls:
                    print("일일 호출 한도 보호로 본문 수집을 중단합니다.")
                    break
                res = call(args.item_op, {"faqNo": fid}, retries=2)
                calls += 1
                out.write(json.dumps({"faqNo": fid, "detail": res}, ensure_ascii=False) + "\n")
        print(f"본문 수집 완료: {len(load_jsonl_ids(DETAIL_FILE))}건")
    print(f"완료: 목록 {len(seen)}건 -> {LIST_FILE}")


if __name__ == "__main__":
    main()
