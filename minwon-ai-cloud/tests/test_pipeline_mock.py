"""실제 API 없이 가짜 응답으로 수집 → 데이터셋 → 베이스라인 흐름을 점검한다.

실행:  python tests/test_pipeline_mock.py
(임시 폴더에서 돌기 때문에 실제 data/ 폴더는 건드리지 않음)
"""
import random
import runpy
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

SRC = Path(__file__).resolve().parents[1]
AGENCIES = {
    "국세청": ["종합소득세 신고 기한 문의", "연말정산 공제 서류", "부가가치세 환급 지연", "세금 체납 분납 신청"],
    "경찰청": ["불법 주정차 신고 처리", "교통사고 사실확인원 발급", "보이스피싱 피해 신고", "운전면허 갱신 절차"],
    "국토교통부": ["아파트 관리비 부과 기준", "전세사기 피해 지원", "도로 소음 방음벽 설치", "주택 청약 자격 문의"],
    "보건복지부": ["기초연금 수급 자격", "장애인 활동지원 시간", "의료급여 신청 서류", "긴급복지 생계지원"],
    "고용노동부": ["실업급여 수급 기간", "임금 체불 진정 방법", "육아휴직 급여 신청", "산재 보상 절차"],
}


def fake_records(n):
    out = []
    for i in range(n):
        anc = random.choice(list(AGENCIES))
        t = random.choice(AGENCIES[anc]) + random.choice(["", " 관련 문의", "에 대해", " 요청드립니다", " 확인 부탁"]) + f" {random.randint(1, 999)}"
        out.append({"faqNo": str(100000 + i), "title": t, "ancName": anc, "ancCode": "1",
                    "regDate": "20240115120000", "dutySctnNm": "tqapttn"})
    return out


ALL = fake_records(1500)


def fake_get(url, timeout=30):
    from urllib.parse import parse_qs, urlparse
    q = parse_qs(urlparse(url).query)
    page, per = int(q["firstIndex"][0]), int(q["recordCountPerPage"][0])
    month = q.get("regFrom", ["20240101"])[0][4:6]
    pool = [r for i, r in enumerate(ALL) if i % 3 == (int(month) % 3)]  # 월별로 다른 데이터
    chunk = pool[(page - 1) * per: page * per]
    body = {"body": {"resultCode": "S00", "resultCount": len(pool), "items": {"item": chunk}}}  # 중첩 envelope 가정
    resp = mock.Mock(status_code=200, text="")
    resp.raise_for_status = lambda: None
    resp.json = lambda: body
    return resp


def run(script, *argv):
    sys.argv = [script, *argv]
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    random.seed(0)
    tmp = Path(tempfile.mkdtemp())
    for d in ["scripts", "ml"]:
        shutil.copytree(SRC / d, tmp / d)
    (tmp / ".env").write_text("DATA_GO_KR_KEY=TEST%2BKEY\n", encoding="utf-8")
    sys.path.insert(0, str(tmp / "scripts"))
    with mock.patch("requests.get", side_effect=fake_get):
        run(str(tmp / "scripts" / "collect_qna.py"), "--start", "20240101", "--end", "20240331", "--per-page", "100")
        run(str(tmp / "scripts" / "collect_qna.py"), "--start", "20240101", "--end", "20240331")  # 재실행 시 이어받기 확인
    n = sum(1 for _ in (tmp / "data/raw/qna_list.jsonl").open(encoding="utf-8"))
    assert n == 1500, n
    run(str(tmp / "ml" / "build_dataset.py"), "--top-k", "5", "--min-count", "10", "--eval-size", "50")
    run(str(tmp / "ml" / "baseline_tfidf.py"))
    assert (tmp / "models/baseline_tfidf.joblib").exists()
    print("\n[통과] 수집(중복 없이 1500건, 재실행 이어받기) → 데이터셋 → 베이스라인 학습까지 정상 동작")
    shutil.rmtree(tmp)
