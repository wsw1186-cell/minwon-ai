# 민원도우미 AI

공공데이터(국민권익위원회 민원정책 질의응답) **14,655건**을 바탕으로 민원의 **처리 기관·담당 부서를 추천**하고, **거주 지역의 비슷한 과거 민원 답변**을 찾아 주며, 로컬 AI로 **근거가 확인된 문장만으로 회신 초안**을 만드는 Streamlit 서비스입니다.
풀스택 수업 프로젝트(1인 개발, 7주) 결과물이며 실제 행정기관 사이트가 아닙니다.

- **온라인 시연판:** https://minwon-ai.streamlit.app (로그인 없음 · 오래 접속이 없으면 잠들어 있어 깨우는 데 1~2분)
- **최종 보고서:** [minwon-ai-cloud/reports/final_report.md](minwon-ai-cloud/reports/final_report.md)
- **프로젝트 전체 소스코드는 [`minwon-ai-cloud/`](minwon-ai-cloud) 폴더**에 있습니다. (온라인 배포 경로를 유지하려고 폴더 이름을 바꾸지 않았습니다.)

## 실행 모드

| 모드 | 조건 | 동작 |
|---|---|---|
| 온라인 시연판 | Ollama 없음 (Streamlit Cloud) | 처리 기관·부서 추천, 지역별 유사 사례(키워드 검색 BM25). 답변 초안은 안내만 표시 |
| 로컬 전체판 | Ollama + EXAONE 3.5 2.4B · bge-m3 | 위 기능 + 의미 검색 + 근거 검증 회신 초안 |

## 실행 방법

**Windows:** Python 3.10 이상 설치("Add python.exe to PATH" 체크) 후 `minwon-ai-cloud/실행하기.bat` 더블클릭 (처음 한 번 패키지 설치 2~5분)

**다른 OS:**
```
cd minwon-ai-cloud
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

**로컬 전체판 (선택, 모델 약 3GB):** [Ollama](https://ollama.com) 설치 후
```
ollama pull exaone3.5:2.4b
ollama pull bge-m3
python -m rag.build_index      # 임베딩 색인 생성 (CPU에서 수십 분, 용량 때문에 저장소에는 색인 미포함)
```

## 폴더 구조

```
.streamlit/config.toml     온라인 배포용 설정(테마·메뉴)      requirements.txt   온라인 배포용 패키지
minwon-ai-cloud/           ── 프로젝트 전체 ──
├── app/                   Streamlit 화면: streamlit_app.py(메인), pages/1_사용자_테스트.py, style.py(디자인·메뉴)
├── rag/                   서비스 로직
│   ├── pipeline.py        기관·부서 분류(TF-IDF+로지스틱 회귀), 검색, 초안, 문장별 근거 검증, 회신문 작성
│   ├── retriever.py       BM25 / bge-m3 임베딩 검색, 거주 지역 우선
│   ├── agency.py          기관명 → 기관 유형, 회신 기관명
│   ├── ollama_client.py   로컬 LLM 연결 (없으면 시연판 모드로 자동 전환)
│   ├── build_index.py     임베딩 색인 생성
│   ├── make_queries.py · eval_retrieval.py     3주차 검색 평가 (Recall@5)
│   ├── eval_draft.py · eval_draft_v2.py        5주차 초안 평가 (개선 전·후)
│   └── user_test.py       6주차 사용자 테스트 기록·집계
├── ml/                    분류 데이터셋 생성·TF-IDF 베이스라인 (1~2주차)
├── scripts/               공공데이터포털 API 수집 (collect_qna.py 목록, collect_detail.py 본문)
├── notebooks/             KLUE-RoBERTa 비교 실험 (Colab)
├── tests/                 자동 테스트 6종 (가짜 데이터·가짜 LLM, Ollama 불필요)
├── data/raw/              수집 원본 (목록 18,744건, 본문 14,655건)
├── data/processed/        분류·검색 평가용 데이터셋
├── logs/                  5주차 초안 생성 기록, 6주차 사용자 테스트 기록(익명)
├── reports/               최종 보고서, 주차별 실험 보고서, 초안 판정 근거 CSV
├── 실행하기.bat            Windows 원클릭 실행
├── run_*.bat              주차별 수집·평가 재현 스크립트
├── requirements.txt       로컬 실행용 패키지 (수집·평가 포함)
└── .env.example           API 키·Ollama 설정 예시 (실제 키는 .env에만, 저장소에 올리지 않음)
```

## 테스트

```
cd minwon-ai-cloud
python tests/test_pipeline_mock.py   # 수집 → 데이터셋 → 베이스라인
python tests/test_rag_mock.py        # 색인 → 검색 평가
python tests/test_app_mock.py        # 화면: 분석 → 초안 → 근거 없는 문장 제외
python tests/test_region_mock.py     # 지역 우선 검색 · 회신 기관명
python tests/test_user_test_mock.py  # 사용자 테스트 화면 · 집계
python tests/test_cloud_mode.py      # Ollama 없을 때 시연판 모드
```

## 데이터 출처
공공데이터포털 「국민권익위원회_민원정책 질의응답조회서비스」
