"""로컬 Ollama 호출 (임베딩·생성). 외부 유료 API 없이 PC 안에서만 동작."""
import json
import os
import urllib.request
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "exaone3.5:2.4b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")


_AVAILABLE = None


def available(timeout=1.5):
    """Ollama 서버에 연결되는지(한 번만 확인). 클라우드 배포처럼 Ollama가 없으면 False → 키워드 검색·초안 생성 끔."""
    global _AVAILABLE
    if _AVAILABLE is None:
        try:
            urllib.request.urlopen(URL + "/api/tags", timeout=timeout)
            _AVAILABLE = True
        except Exception:  # noqa: BLE001 - 연결 실패 원인과 무관하게 '사용 불가'
            _AVAILABLE = False
    return _AVAILABLE


def _post(path, payload, timeout=600):
    req = urllib.request.Request(URL + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read())


def embed(texts, model=EMBED_MODEL):
    """texts: list[str] -> list[list[float]]"""
    return _post("/api/embed", {"model": model, "input": texts})["embeddings"]


def generate(prompt, model=LLM_MODEL, temperature=0.2, max_tokens=400, system=None):
    payload = {"model": model, "prompt": prompt, "stream": False,
               "options": {"temperature": temperature, "num_predict": max_tokens}}
    if system:
        payload["system"] = system
    return _post("/api/generate", payload)["response"].strip()
