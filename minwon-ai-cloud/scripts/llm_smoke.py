"""로컬 LLM(Ollama) 동작·속도 확인."""
import json
import time
import urllib.request

PROMPT = ("다음 민원에 대해 공무원이 회신할 답변 초안을 3문장으로 작성하세요.\n"
          "민원: 아파트 정문 앞에 매일 저녁 불법 주차가 많아 아이들 통학이 위험합니다. 단속해 주세요.")
for model in ["exaone3.5:2.4b"]:
    body = json.dumps({"model": model, "prompt": PROMPT, "stream": False,
                       "options": {"temperature": 0.2, "num_predict": 300}}).encode()
    t = time.time()
    req = urllib.request.Request("http://localhost:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    res = json.loads(urllib.request.urlopen(req, timeout=600).read())
    dt = time.time() - t
    tps = res.get("eval_count", 0) / max(res.get("eval_duration", 1) / 1e9, 1e-9)
    print(f"[{model}] 총 {dt:.1f}초, 생성 속도 {tps:.1f} 토큰/초\n{res['response']}\n")
