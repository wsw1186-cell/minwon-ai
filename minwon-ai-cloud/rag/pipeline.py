"""민원 1건 처리 파이프라인: 기관·부서 추천 → 유사 과거 답변 검색 → 근거 기반 답변 초안."""
import re
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

from rag.agency import EDU, METRO, SIGUNGU, agency_group, reply_name, sido_of
from rag.retriever import ROOT, Retriever

PROC = ROOT / "data" / "processed"
DEPT_SETS = {"식품의약품안전처": "dept_mfds", "서울특별시교육청": "dept_sen"}
DEPT_MODEL_FOR = {"식품의약품안전처": "식품의약품안전처", EDU: "서울특별시교육청"}  # 교육청은 서울시교육청 조직 기준
LOCAL_RATIO = 0.9  # 내 지역 사례는 전국 최고 관련도의 90% 이상일 때만 우선 노출


def _tfidf(class_weight="balanced"):
    return make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), min_df=2, sublinear_tf=True, max_features=200000),
        LogisticRegression(max_iter=3000, C=5.0, class_weight=class_weight))


def sqrt_weights(labels):
    """클래스 불균형 완화: 'balanced'(건수에 반비례)는 소수 기관을 과하게 예측해서 제곱근 반비례로 완화."""
    import numpy as np
    cnt = pd.Series(labels).value_counts()
    return {c: float(np.sqrt(cnt.max() / n)) for c, n in cnt.items()}


def train_classifiers(min_count=80):
    """실행 PC의 scikit-learn 버전 차이 문제를 피하려고, 시작 시 CSV로 바로 학습한다 (수 초 소요)."""
    import json
    models = {}
    rows = [json.loads(l) for l in (ROOT / "data" / "raw" / "qna_list.jsonl").open(encoding="utf-8")]
    df = pd.DataFrame({"text": [r["title"] for r in rows], "label": [agency_group(r["ancName"]) for r in rows]})
    df = df.drop_duplicates("text")
    keep = df["label"].value_counts()[lambda c: c >= min_count].index
    df = df[df["label"].isin(keep)]
    models["agency"] = _tfidf(sqrt_weights(df["label"])).fit(df["text"], df["label"])  # 기관 유형 분류 (시·군·구청 / 교육청 / 중앙부처…)
    for agency, ds in DEPT_SETS.items():
        p = PROC / ds / "train.csv"
        if p.exists():
            d = pd.read_csv(p).fillna("")
            models[agency] = _tfidf().fit(d["text_full"], d["label"])  # 기관 내 국 단위 부서 분류
    return models


def top_probs(model, text, k=3):
    proba = model.predict_proba([text])[0]
    order = proba.argsort()[::-1][:k]
    return [(model.classes_[i], float(proba[i])) for i in order]


PROMPT = """당신은 {agency} 민원 담당 공무원입니다. 아래 [근거]의 내용만 사용해 민원에 대한 회신 본문을 작성하세요.

규칙:
1. [1]이 이 민원과 가장 비슷한 과거 사례입니다. [1]을 중심으로 답하고, [2] 이후는 [1]과 같은 내용을 보충할 때만 쓰세요.
2. 인사말과 맺음말은 쓰지 말고 본문만 2~4문장으로 작성.
3. 민원인이 근거 자료를 모른다고 생각하고, 결론만 말하지 말고 그 이유(어떤 기준·절차·법령 때문인지)를 "~에 따라", "~이므로"처럼 풀어서 설명.
4. 근거에서 '누가'(기관·사업자·민원인) '무엇을 해야 하는지'를 바꾸지 말고, 근거의 표현을 가능한 그대로 사용. 근거와 반대되는 말을 하지 말 것.
5. 모든 문장은 [근거]에 있는 내용이어야 하며, 내부 확인용으로 문장 끝에만 [번호]를 붙이세요. "[근거]"라는 단어나 "~에 따르면" 같은 출처 문구는 본문에 쓰지 마세요.
6. [근거]에 없는 사실(전화번호, 일정, 처리 기간, 조치 약속, 법령 이름 등)은 절대 쓰지 말 것.

예시)
[근거] [1] 답변: 수입식품은 수입신고 시 성분 검사를 거쳐 통관됩니다. 관련 법령: 수입식품안전관리 특별법
[본문] 수입식품안전관리 특별법에 따라 수입식품은 수입신고 단계에서 성분 검사를 거쳐야 통관될 수 있습니다 [1].

[민원]
{query}

[근거]
{context}

[본문]"""


def build_context(hits, max_chars=600, first_chars=1200):
    parts = []
    for i, h in enumerate(hits, 1):
        n = first_chars if i == 1 else max_chars  # 가장 비슷한 사례는 더 길게
        laws = ", ".join(h["laws"][:3]) if h["laws"] else "없음"
        parts.append(f"[{i}] 질문: {h['title']}\n답변: {h['answer'][:n]}\n관련 법령: {laws}")
    return "\n\n".join(parts)


def split_sentences(text):
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"([.!?])\s*((?:\[\d+\]\s*)+)", lambda m: " " + m.group(2).strip() + m.group(1) + " ", text)  # "다. [1]" → "다 [1]."
    text = re.sub(r"((?:\[\d+\])+)\s+(?=[가-힣A-Za-z0-9])", r"\1. ", text)  # "…다 [1] 다음 문장" → 문장 경계
    text = re.sub(r"(니다|세요|어요|해요)\s+(?=[가-힣])", r"\1. ", text)  # 마침표 없이 이어 쓴 경우
    return [x.strip() for x in re.split(r"(?<=[^\d][.!?])\s+", text) if len(x.strip()) > 1]


BOILER = re.compile(r"안녕하(십니까|세요)|답변 ?드리겠습니다|말씀드리겠습니다|감사(합|드립)니다|검토 결과|알려드립니다|답변드립니다|민원요지|신청하신 민원|문의(해|하여) 주시|연락(주시|해 주시)|관심을 가져|^\\d+\\.?$")


def is_boiler(s):
    return bool(BOILER.search(s)) or len(re.sub(r"[^가-힣a-zA-Z0-9]", "", s)) < 6


SOURCE_TAG = re.compile(r"\[근거\]\s*(\[\d+\]\s*)?(와|과)?\s*(에 따르면|에 따라|에 명시된 바와 같이|에 명시된 바에 따르면|를 통해)?\s*,?\s*")
LEAD_FRAG = re.compile(r"^(와|과)?\s*(에|를|와)\s*(따르면|따라|통해|명시된 바와 같이|명시된 바에 따르면)\s*,?\s*")


ORPHAN = re.compile(r"(?:(?<=\s)|^)(?:에서도|에서|에|과|와|의|를|을)\s+(?:같은 사례에서 보듯이|명확히 언급되었듯이|명시된 대로|제시된|내용을 참고하여|따르면|따라|명시된 바와 같이|명시된 바에 따르면|통해)\s*,?\s*")
PREFIX = re.compile(r"^\s*(\[?본문\]?|답변)\s*:?\s*")


def clean_sentence(s):
    """LLM이 남긴 내부 표기 제거: '[근거] 에 따르면', 잘린 '에 따르면', '[관련 법령: X]' → 「X」, 굵게 표시."""
    s = SOURCE_TAG.sub("", s)
    s = re.sub(r"\[관련 법령:\s*([^\]]+)\]", r"「\1」", s)
    s = LEAD_FRAG.sub("", s.replace("**", "")).strip()
    s = PREFIX.sub("", s)  # 'answer:'·'[본문]' 머리말
    s = ORPHAN.sub("", s).strip()  # 번호를 지우고 남은 '에 따라'·'에서도 명확히 언급되었듯이' 등 (조사는 띄어 쓰지 않으므로 앞이 공백이면 고아 조사)
    return s


def is_fragment(s):
    """회신문에 넣으면 안 되는 조각: 너무 짧음, 메뉴 경로 조각, '관련 법령:' 나열, 쉼표로 끝남."""
    core = re.sub(r"[^가-힣]", "", s)
    return (len(core) < 12 or s.startswith("관련 법령") or "→" in s[-3:] or s.rstrip(". ").endswith(",")
            or "관련 근거 번호" in s)


def verify_sentences(draft, hits, threshold=0.18):
    """문장별 근거 검증: 각 문장을 근거 답변의 문장들과 비교(문자 n-gram 코사인 유사도).
    가장 비슷한 근거 문장과의 유사도가 threshold 이상이면 그 근거 번호를 붙여 '채택', 아니면 '제외'."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    src = [(i, s) for i, h in enumerate(hits, 1) for s in split_sentences(h["answer"] + " " + h["title"])
           if not is_boiler(s)]
    src += [(i, f"관련 법령 {law}") for i, h in enumerate(hits, 1) for law in (h.get("laws") or [])]
    sents = [clean_sentence(re.sub(r"\s*\[\d+\]\s*", " ", s).strip()) for s in split_sentences(draft)]
    sents = [s for s in sents if not is_boiler(s) and not is_fragment(s)]  # 인사말·맺음말은 고정 문구로 대체
    if not src or not sents:
        return [], sents
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 3)).fit([s for _, s in src] + sents)
    sim = cosine_similarity(vec.transform(sents), vec.transform([s for _, s in src]))
    kept, dropped = [], []
    for k, s in enumerate(sents):
        j = sim[k].argmax()
        if sim[k, j] >= threshold:
            body = re.sub(r"\s+", " ", s).rstrip(". ")
            kept.append({"sentence": f"{body} [{src[j][0]}].", "clean": f"{body}.", "source": src[j][0],
                         "score": float(sim[k, j]), "evidence": src[j][1]})
        else:
            dropped.append(s)
    return kept, dropped


def summarize_query(query, n=40):
    q = re.sub(r"\s+", " ", query).strip()
    sents = [x.rstrip(".?! ") for x in re.split(r"(?<=[.?!])\s", q)]
    sents = [x for x in sents if len(x) > 5 and not re.match(r"^(안녕하|반갑|수고|죄송)", x)] or sents  # 인사말은 요지에서 제외
    first = sents[0]
    return first if len(first) <= n else first[:n].rstrip() + "…"


def _heading(title):
    """근거 사례 제목을 소제목으로: 물음표·'문의/질의' 꼬리 제거."""
    import html as _html
    t = re.sub(r"\s+", " ", _html.unescape(title)).strip().strip("'\"").rstrip("?？ ")
    t = re.sub(r"\s*(에 관한|관련)?\s*(문의|질의)(드립니다|합니다)?$", "", t).strip()
    q = re.sub(r"(은|는|이|가)?\s*(언제\s*인가요|언제인가요|어디인가요|어떻게\s*(되나요|하나요|해야\s*하나요|하면\s*되나요)|무엇인가요|가능한가요|있나요|인가요|되나요|하나요)$", "", t).strip()
    if q != t:
        t = q + " 안내"  # 질문형 제목 → '○○ 안내'
    if re.search(r"(요|까)$", t):
        return "검토 결과"  # 바꾸기 어려운 질문형 제목은 일반 소제목으로
    return t or "검토 결과"


def compose_reply(query, kept, hits, agency):
    """민원인에게 보낼 회신문(공문체): 인사 → 요지 → 근거 사례별 소제목+설명 → 관련 법령 → 문의처 → 맺음.
    본문 문장은 모두 근거 검증을 통과한 문장만 쓰고, 나머지는 고정 문구."""
    used = []
    for k in kept:  # 문장이 나온 근거 사례 순서대로 묶기
        if k["source"] not in used:
            used.append(k["source"])
    laws = []
    for i in used:
        for law in hits[i - 1].get("laws") or []:
            if law not in laws:
                laws.append(law)
    name = agency or "담당 기관"
    lines = [f"안녕하십니까? {name}입니다.", "",
             f"평소 행정에 관심을 가져 주셔서 감사드리며, 문의하신 \"{summarize_query(query)}\"에 대해 아래와 같이 답변드립니다.", ""]
    n = 1
    for i in used:
        body = " ".join(k["clean"] for k in kept if k["source"] == i)
        lines += [f"{n}. {_heading(hits[i - 1]['title'])}", f"   {body}", ""]
        n += 1
    if laws:
        lines += [f"{n}. 관련 근거", "   " + ", ".join(f"「{law}」" for law in laws[:4]), ""]
        n += 1
    # 문의처: 근거 사례가 회신 기관 자신의 것일 때만 실제 부서명 사용
    dept = next((hits[i - 1].get("dept") for i in used if hits[i - 1].get("agency") == agency and hits[i - 1].get("dept")), "")
    dept = dept.split()[-1] if dept else ""  # 과거 사례의 세부 소속(지원청·지방청)은 민원인마다 달라 '과' 단위만 표기
    where = f"{name} {dept}" if dept else f"{name} 담당 부서"
    lines += [f"귀하의 궁금증 해소에 도움이 되었기를 바라며, 추가로 궁금하신 사항은 {where}로 문의해 주시면 친절히 안내해 드리겠습니다.",
              "", "감사합니다."]
    return "\n".join(lines)


def draft_answer(query, hits, agency, threshold=0.18, region=None):
    """반환: (민원인용 회신문, 채택 문장 목록, 제외 문장 목록, LLM 원문)"""
    from rag.ollama_client import generate
    raw = generate(PROMPT.format(agency=agency or "공공기관", query=query, context=build_context(hits)),
                   temperature=0.1, max_tokens=400)
    kept, dropped = verify_sentences(raw, hits, threshold)
    if not kept:
        return None, kept, dropped, raw
    return compose_reply(query, kept, hits, reply_name(agency, region)), kept, dropped, raw


class MinwonAssistant:
    def __init__(self):
        from rag import ollama_client
        self.models = train_classifiers()
        self.llm_ok = ollama_client.available()  # Ollama가 없으면(클라우드 시연판) 임베딩 검색 대신 키워드 검색(BM25)
        self.retriever = Retriever(use_dense=self.llm_ok)

    def classify(self, query):
        agencies = top_probs(self.models["agency"], query, k=3)
        depts = {g: top_probs(self.models[a], query, k=3) for g, a in DEPT_MODEL_FOR.items() if a in self.models}
        return agencies, depts

    def focus(self, hits, min_sim=0.72, max_n=4):
        """초안에 쓸 근거: 1순위 사례 + 그와 같은 주제의 사례만 (다른 주제 사례로 답하는 오류 방지)."""
        ok = self.retriever.related_to_first([h["id"] for h in hits], min_sim)
        return [h for h, o in zip(hits, ok) if o][:max_n]

    def search(self, query, k=5, agency=None, region=None):
        """region(예: '경기도 수원시')을 주면 그 지역 사례 중 관련도가 충분한 것을 앞에 두고 나머지는 전국 사례로 채움."""
        mode = "dense" if self.retriever.emb is not None else "bm25"
        hits = self.retriever.search(query, k=k, mode=mode, agency=agency)
        locals_ = self.local_agencies(agency, region)
        if not locals_:
            return hits
        best = hits[0]["score"] if hits else 0
        local = []
        for name in locals_:
            local += [h for h in self.retriever.search(query, k=k, mode=mode, agency=name)
                      if h["score"] >= best - abs(best) * (1 - LOCAL_RATIO)]
        local.sort(key=lambda h: -h["score"])
        seen, out = set(), []
        for h in local + hits:
            if h["id"] in seen:
                continue
            seen.add(h["id"])
            out.append(dict(h, rank=len(out) + 1, local=h["agency"] in locals_))
        return out[:k]

    def local_agencies(self, agency, region):
        """선택 지역에 해당하는 실제 기관명(데이터에 있는 것만): 시·군·구청, 해당 시·도 교육청."""
        if not region:
            return []
        names = {d["agency"] for d in self.retriever.docs}
        cand = {SIGUNGU: [region], EDU: [sido_of(region) + "교육청"], METRO: [sido_of(region)]}
        if agency in cand:
            pick = cand[agency]
        elif agency is None:
            pick = [region, sido_of(region) + "교육청", sido_of(region)]
        else:
            pick = []  # 중앙부처는 지역과 무관
        return [n for n in pick if n in names]


def dept_name(dept, agency):
    """담당부서 표기를 '과' 단위로 통일: 기관명·지역·소속기관(경찰서·세무서·교육지원청 등)을 떼고 마지막 단위만 남김.
    예) 경기도북부경찰청 일산동부경찰서 청문감사인권관 → 청문감사인권관, 스마트도시국 도로과 → 도로과"""
    name = (dept or "").replace(agency or "", "").strip()
    return name.split()[-1] if name.split() else "(부서 정보 없음)"


def dept_from_hits(hits, agency=None, k=3):
    """전용 분류 모델이 없는 기관용: 유사 과거 사례의 담당부서를 순위 가중(1/순위)으로 투표.
    기관마다 국·소속기관 이름이 달라 모든 기관을 '과' 단위로 모아 집계한다.
    반환: [(부서명, 비율, 근거 사례 수)]"""
    score, count = {}, {}
    for i, h in enumerate(hits, 1):
        if agency and agency not in (h["agency"], h.get("group")):
            continue
        name = dept_name(h["dept"], h["agency"])
        score[name] = score.get(name, 0) + 1 / i
        count[name] = count.get(name, 0) + 1
    total = sum(score.values()) or 1
    return sorted(((n, s / total, count[n]) for n, s in score.items()), key=lambda x: -x[1])[:k]
