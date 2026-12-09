# 민원도우미 AI

공공데이터(국민권익위원회 민원정책 질의응답) **14,655건**을 바탕으로 민원의 **처리 기관·담당 부서를 추천**하고, **거주 지역의 비슷한 과거 민원 답변**을 찾아 주며, 로컬 AI로 **근거가 확인된 문장만으로 회신 초안**을 만드는 Streamlit 서비스입니다.
풀스택 수업 프로젝트(1인 개발, 7주) 결과물이며 실제 행정기관 사이트가 아닙니다.

- **온라인 시연판:** https://minwon-ai.streamlit.app (로그인 없음 · 오래 접속이 없으면 잠들어 있어 깨우는 데 1~2분)
- **최종 보고서:** [minwon-ai-cloud/reports/final_report.md](minwon-ai-cloud/reports/final_report.md)

## 실행 모드

| 모드 | 조건 | 동작 |
|---|---|---|
| 온라인 시연판 | Ollama 없음 (Streamlit Cloud) | 처리 기관·부서 추천, 지역별 유사 사례(키워드 검색 BM25). 답변 초안은 안내만 표시 |
| 로컬 전체판 | Ollama + EXAONE 3.5 2.4B · bge-m3 | 위 기능 + 의미 검색 + 근거 검증 회신 초안 |

## 저장소 구성 (온라인 시연판 배포 코드)

```
.streamlit/config.toml            화면 테마·메뉴 설정
requirements.txt                  배포 패키지 목록
minwon-ai-cloud/
├── app/
│   ├── streamlit_app.py          메인 화면: 지역 선택 → 민원 입력 → 기관·부서 / 유사 사례 / 답변 초안 탭
│   ├── pages/1_사용자_테스트.py   6주차 사용자 테스트 화면
│   ├── style.py                  디자인(CSS)·공통 메뉴
│   └── user_test_tasks.json      사용자 테스트 과제
├── rag/
│   ├── pipeline.py               분류(TF-IDF+로지스틱 회귀)·검색·초안·문장별 근거 검증·회신문 작성
│   ├── retriever.py              BM25 / bge-m3 임베딩 검색, 지역 우선
│   ├── agency.py                 기관명 → 기관 유형, 회신 기관명
│   ├── ollama_client.py          로컬 LLM 연결 (없으면 시연판 모드로 전환)
│   └── user_test.py              사용자 테스트 기록·집계
├── data/raw/                     수집 원본 (목록 18,744건, 본문 14,655건)
├── data/processed/               부서 분류 학습 데이터 (식약처·서울시교육청)
└── reports/                      최종 보고서, 주차별 실험 보고서
```

데이터 수집 스크립트, 분류 실험, 평가 스크립트, 자동 테스트 6종, 초안 판정 근거 CSV, Windows용 `실행하기.bat`은 **제출 코드 압축본(민원도우미AI_제출코드.zip)** 에 들어 있습니다.

## 로컬 실행

```
pip install -r requirements.txt
streamlit run minwon-ai-cloud/app/streamlit_app.py
```

## 데이터 출처
공공데이터포털 「국민권익위원회_민원정책 질의응답조회서비스」
