"""과거 민원 질의응답 검색기: BM25 / 임베딩(dense) / 하이브리드(RRF)."""
import json
import re
from pathlib import Path

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer

from rag.agency import agency_group

ROOT = Path(__file__).resolve().parents[1]
DETAIL = ROOT / "data" / "raw" / "qna_detail.jsonl"
INDEX = ROOT / "models" / "index"


def load_corpus(path=DETAIL):
    docs, seen = [], set()
    for line in Path(path).open(encoding="utf-8"):
        try:
            r = json.loads(line)
        except ValueError:  # 수집 중 끊겨 잘린 줄은 건너뜀
            continue
        if str(r["faqNo"]) in seen:  # 중복 실행으로 같은 문서가 두 번 저장된 경우 대비
            continue
        seen.add(str(r["faqNo"]))
        docs.append({
            "id": str(r["faqNo"]), "title": r.get("title") or "", "question": r.get("question") or "",
            "answer": r.get("answer") or "", "laws": r.get("laws") or [],
            "agency": r.get("ancName") or "", "dept": r.get("deptName") or "",
            "group": agency_group(r.get("ancName") or ""),
        })
    return docs


def doc_text(d):
    return (d["title"] + "\n" + d["question"][:500]).strip()


def tokenize(text):
    """한국어용 간단 토크나이저: 어절 + 어절 내부 문자 bigram (형태소 분석기 없이 동작)."""
    toks = []
    for w in re.findall(r"[가-힣]+|[a-zA-Z]+|\d+", text.lower()):
        toks.append(w)
        if len(w) > 1 and re.match(r"[가-힣]", w):
            toks += [w[i:i + 2] for i in range(len(w) - 1)]
    return toks


# 키워드 검색용 질의 정리: 민원 문장에 흔한 인사·질문 표현이 점수를 독차지하지 않도록 제거
# (검수 질의 142건: Recall@5 0.655 → 0.718, Recall@1 0.528 → 0.507)
QUERY_STOP = re.compile(r"안녕하세요|감사합니다|혹시|정말|너무|좀|어떻게|어디에|어디서|어디로|무엇|언제|누구|어떤|있나요|있을까요|있는지|하나요|되나요|인가요|일까요|할까요|궁금(합니다|해요|하네요|한데요)?|알고\s?싶(어요|습니다|은데요)?|알려\s?주(세요|시면)|도움(을|이)?|받을\s?수|방법(이|을)?|문의(드립니다)?|해\s?주세요|가능한가요|싶어요|싶습니다|해야\s?하나요|하면\s?되나요|필요한가요|드립니다|합니다|입니다|있어요|있습니다|해요|요즘|최근에?|제가|저는|저희")


def clean_query(q):
    return QUERY_STOP.sub(" ", q)


class BM25:
    def __init__(self, texts, k1=1.5, b=0.75):
        self.vec = CountVectorizer(tokenizer=tokenize, lowercase=False, token_pattern=None)
        tf = self.vec.fit_transform(texts).tocsr().astype(np.float32)
        n = tf.shape[0]
        df = np.bincount(tf.indices, minlength=tf.shape[1])
        self.idf = np.log(1 + (n - df + 0.5) / (df + 0.5)).astype(np.float32)
        dl = np.asarray(tf.sum(1)).ravel()
        norm = k1 * (1 - b + b * dl / dl.mean())
        tf = tf.tocoo()
        w = tf.data * (k1 + 1) / (tf.data + norm[tf.row]) * self.idf[tf.col]
        self.W = sparse.csr_matrix((w, (tf.row, tf.col)), shape=tf.shape)

    def scores(self, query):
        q = self.vec.transform([clean_query(query)])
        q.data[:] = 1
        return np.asarray((self.W @ q.T).todense()).ravel()


class Retriever:
    def __init__(self, docs=None, emb_path=INDEX / "emb_bge-m3.npy", use_dense=True):
        self.docs = docs or load_corpus()
        self.emb = None
        if use_dense and Path(emb_path).exists():
            emb = np.load(emb_path)
            ids_path = Path(emb_path).parent / "emb_ids.json"
            ids = json.loads(ids_path.read_text()) if ids_path.exists() else [d["id"] for d in self.docs[: len(emb)]]
            pos = {i: k for k, i in enumerate(ids)}
            # 색인 갱신 전에 새로 수집된 문서는 임베딩이 없으므로, 임베딩이 있는 문서만 사용
            missing = sum(d["id"] not in pos for d in self.docs)
            if missing:
                print(f"[안내] 임베딩이 없는 문서 {missing}건은 제외합니다 (python -m rag.build_index 로 갱신).")
            self.docs = [d for d in self.docs if d["id"] in pos]
            self.emb = emb[[pos[d["id"]] for d in self.docs]]
        self.bm25 = BM25([doc_text(d) for d in self.docs])

    def related_to_first(self, ids, min_sim=0.72):
        """1순위 문서와 같은 주제인지(문서 임베딩 코사인 ≥ min_sim). 임베딩이 없으면 모두 True."""
        if self.emb is None or not ids:
            return [True] * len(ids)
        pos = {d["id"]: i for i, d in enumerate(self.docs)}
        v = self.emb[[pos[i] for i in ids]]
        v = v / np.linalg.norm(v, axis=1, keepdims=True)
        return [bool(x >= min_sim) or j == 0 for j, x in enumerate(v @ v[0])]

    def _dense_scores(self, query):
        from rag.ollama_client import embed
        q = np.asarray(embed([query])[0], dtype=np.float32)
        q /= np.linalg.norm(q) + 1e-9
        return self.emb @ q

    def search(self, query, k=5, mode="hybrid", agency=None, rrf_k=60):
        mask = None
        if agency:
            mask = np.array([agency in (d["agency"], d["group"]) for d in self.docs])  # 기관명 또는 기관 유형
        def rank(s):
            if mask is not None:
                s = np.where(mask, s, -np.inf)
            return np.argsort(-s)
        if mode == "bm25" or (mode != "bm25" and self.emb is None):
            scores = self.bm25.scores(query)
        elif mode == "dense":
            scores = self._dense_scores(query)
        else:  # hybrid: Reciprocal Rank Fusion
            scores = np.zeros(len(self.docs))
            for o in (rank(self.bm25.scores(query))[:200], rank(self._dense_scores(query))[:200]):
                scores[o] += 1.0 / (rrf_k + np.arange(1, len(o) + 1))
        order = rank(scores)
        out = []
        for i in order[:k]:
            if not np.isfinite(scores[i]) or (mask is not None and not mask[i]):
                break  # 필터에 맞는 문서가 k개보다 적은 경우
            out.append(dict(self.docs[i], rank=len(out) + 1, score=float(scores[i])))
        return out
