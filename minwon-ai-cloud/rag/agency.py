"""기관명 → 기관 유형 그룹. 지역만 다른 기관(수원시 vs 김해시)은 민원 내용으로 구분할 수 없으므로 묶는다."""
import re

SIGUNGU = "시·군·구청 (거주지 관할)"
EDU = "시·도 교육청 (거주지 관할)"
METRO = "광역 시·도청 (거주지 관할)"


def agency_group(name: str) -> str:
    name = (name or "").strip()
    if "교육청" in name:
        return EDU
    parts = name.split()
    if len(parts) >= 2 and re.search(r"(시|군|구)$", parts[-1]):
        return SIGUNGU
    if re.search(r"(특별시|광역시|특별자치시|특별자치도|도)$", name) and len(parts) == 1:
        return METRO
    return name  # 중앙부처 등은 기관명 그대로


def sido_of(region):
    """'경기도 수원시' → '경기도'"""
    return region.split()[0] if region else None


def reply_name(group, region=None):
    """회신문에 넣을 실제 기관명. 지역을 고르지 않았으면 일반 표기."""
    if not region:
        return {SIGUNGU: "○○시(군·구)청", EDU: "○○교육청", METRO: "○○시·도청"}.get(group, group)
    sido = sido_of(region)
    if group == SIGUNGU:
        return " ".join(region.split()[1:]) + "청"  # 경기도 수원시 → 수원시청, 서울특별시 강동구 → 강동구청
    if group == EDU:
        return sido + "교육청"
    if group == METRO:
        return sido + "청"
    return group
