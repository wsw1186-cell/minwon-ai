"""문서 임베딩 생성 (Ollama bge-m3). 이미 계산한 문서는 재사용하고 새 문서만 계산한다.
실행: python -m rag.build_index
"""
import json
import time

import numpy as np

from rag.ollama_client import EMBED_MODEL, embed
from rag.retriever import INDEX, doc_text, load_corpus

docs = load_corpus()
ids = [d["id"] for d in docs]
INDEX.mkdir(parents=True, exist_ok=True)
emb_path = INDEX / f"emb_{EMBED_MODEL.replace(':', '_')}.npy"
ids_path = INDEX / "emb_ids.json"

cache = {}
if emb_path.exists():
    old = np.load(emb_path)
    old_ids = json.loads(ids_path.read_text()) if ids_path.exists() else ids[: len(old)]  # 이전 버전: 앞부분 순서 동일
    cache = dict(zip(old_ids, old))
todo = [i for i, d in enumerate(docs) if d["id"] not in cache]
print(f"전체 {len(docs)}건 중 재사용 {len(docs) - len(todo)}건, 새로 계산 {len(todo)}건", flush=True)

t0, B = time.time(), 32
for s in range(0, len(todo), B):
    idx = todo[s:s + B]
    for i, v in zip(idx, embed([doc_text(docs[i]) for i in idx])):
        v = np.asarray(v, dtype=np.float32)
        cache[docs[i]["id"]] = v / (np.linalg.norm(v) + 1e-9)
    if (s // B) % 20 == 0:
        print(f"  {s + len(idx)}/{len(todo)} ({time.time() - t0:.0f}초)", flush=True)

E = np.stack([cache[i] for i in ids]).astype(np.float32)
np.save(emb_path, E)
ids_path.write_text(json.dumps(ids))
print(f"완료: {E.shape} ({time.time() - t0:.0f}초)")
