"""Ollama 없이 가짜 임베딩/생성으로 검색 파이프라인(색인→질의 생성→평가)을 점검한다.
실행: python tests/test_rag_mock.py   (임시 폴더에서 실행, 실제 데이터는 앞 800건만 복사)
"""
import hashlib
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

SRC = Path(__file__).resolve().parents[1]


def fake_embed(texts, model=None):
    out = []
    for t in texts:
        v = np.zeros(256, dtype=np.float32)
        for i in range(len(t) - 1):
            v[int(hashlib.md5(t[i:i + 2].encode()).hexdigest(), 16) % 256] += 1
        out.append(v.tolist())
    return out


def fake_generate(prompt, **kw):
    title = prompt.split("제목: ")[1].split("\n")[0]
    return title + " 관련해서 궁금합니다"


if __name__ == "__main__":
    tmp = Path(tempfile.mkdtemp())
    shutil.copytree(SRC / "rag", tmp / "rag")
    (tmp / "data/raw").mkdir(parents=True); (tmp / "data/processed").mkdir(parents=True)
    lines = (SRC / "data/raw/qna_detail.jsonl").read_text(encoding="utf-8").splitlines()[:800]
    (tmp / "data/raw/qna_detail.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    sys.path.insert(0, str(tmp))
    import rag.ollama_client as oc
    oc.embed, oc.generate = fake_embed, fake_generate
    runpy.run_module("rag.build_index", run_name="__main__")
    sys.argv = ["x", "--n", "40"]; runpy.run_module("rag.make_queries", run_name="__main__")
    runpy.run_module("rag.eval_retrieval", run_name="__main__")
    from rag.retriever import Retriever
    r = Retriever()
    hits = r.search("학교 급식 알레르기 표시", k=3, mode="hybrid")
    assert len(hits) == 3 and all("answer" in h for h in hits)
    hits2 = r.search("수입식품 신고", k=3, mode="bm25", agency=hits[0]["agency"])
    assert all(h["agency"] == hits[0]["agency"] for h in hits2)
    print("\n[통과] 색인 → 질의 생성 → BM25/임베딩/하이브리드 평가 → 기관 필터 검색 정상")
    shutil.rmtree(tmp)
