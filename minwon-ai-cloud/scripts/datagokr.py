"""공공데이터포털 - 국민권익위원회 민원정책 질의응답 API 공통 모듈."""
import os
import time
from pathlib import Path
from urllib.parse import urlencode

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

BASE = "https://apis.data.go.kr/1140100/CivilPolicyQnaService"
LIST_OP = "PolicyQnaList"
# 상세(본문) 조회 오퍼레이션 이름은 문서에 없어 후보를 순서대로 시도한다.
ITEM_OP_CANDIDATES = ["PolicyQnaItem"]  # 존재 확인됨 (요청 변수는 probe_detail.py로 확인 중)


def service_key() -> str:
    key = os.getenv("DATA_GO_KR_KEY", "").strip()
    if not key:
        raise SystemExit(".env 에 DATA_GO_KR_KEY 를 입력하세요.")
    return key


def call(op: str, params: dict, retries: int = 3, timeout: int = 30) -> dict:
    """Encoding 인증키는 이미 URL 인코딩되어 있으므로 그대로 붙인다(이중 인코딩 방지)."""
    url = f"{BASE}/{op}?serviceKey={service_key()}&{urlencode(params)}"
    last = None
    for i in range(retries):
        try:
            r = requests.get(url, timeout=timeout)
            r.raise_for_status()
            try:
                return r.json()
            except ValueError:
                return {"_raw_text": r.text}
        except requests.RequestException as e:
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"API 호출 실패: {op} {params} -> {last}")


def find_records(obj, key="faqNo"):
    """응답 JSON 구조(envelope)가 문서화되어 있지 않아, key 를 가진 dict 목록을 재귀적으로 찾는다."""
    found = []
    if isinstance(obj, dict):
        if key in obj:
            found.append(obj)
        for v in obj.values():
            found.extend(find_records(v, key))
    elif isinstance(obj, list):
        for v in obj:
            found.extend(find_records(v, key))
    return found


def find_value(obj, key):
    """중첩 JSON 어디에 있든 첫 번째 key 값을 찾는다 (resultCode, resultCount 등)."""
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = find_value(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_value(v, key)
            if r is not None:
                return r
    return None
