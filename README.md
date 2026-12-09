# 🔍 AI 유실물 센터

> 사진 · 음성 · 신고서 · 텍스트, 어떤 방식으로든 잃어버린 물건을 찾아주는 **멀티모달 분실물 매칭 서비스**

경찰청 습득물 공공 데이터를 수집하고, 사용자가 입력한 방식(텍스트·사진·음성·신고서)을 하나의 검색 조건(물품·색상·장소·날짜)으로 변환해 가장 유사한 습득물 **TOP 5**를 일치율과 함께 보여줍니다. 결과는 음성(TTS)으로도 브리핑해 줍니다.

<img width="907" height="911" alt="main" src="https://github.com/user-attachments/assets/5d82d04e-871a-4853-ac0a-653c5878ca7e" />
---

## 주요 기능

| 입력 방식 | 처리 흐름 |
|---|---|
| **텍스트** | 물품명 · 색상 · 장소 · 날짜(달력 선택)를 직접 입력 |
| **사진** | YOLOv8n 객체 탐지 + GPT-4o-mini Vision으로 물품명 · 색상 · 세부 특징 추출 |
| **음성** | Azure Speech STT로 인식 → GPT가 검색 조건 JSON으로 구조화 |
| **신고서(PDF/이미지)** | Azure Document Intelligence OCR → GPT가 항목 추출 |

- 일치율 바와 1위 강조가 있는 결과 카드, 지도·연락처 등 필요한 정보만 표시
- 결측 데이터(연락처 등)는 자동으로 숨김 처리
- 검색 결과를 한국어 음성(Azure TTS)으로 안내

---

## 매칭 알고리즘

두 단계의 하이브리드 방식으로 동작합니다.

**1차: 규칙 기반 점수** (`matcher.py`)

| 항목 | 가중치 |
|---|---|
| 물품 종류 | 45 |
| 색상 | 25 |
| 장소 | 20 |
| 날짜 | 10 |

- 사용자가 **입력한 조건만** 합산해 100점 만점으로 정규화합니다.
- 한국어 동의어 사전(예: 에어팟 = 무선이어폰, 블랙 = 검정)과 문자열 유사도(`difflib`)로 표기 차이를 보정합니다.

**2차: GPT-4o-mini 재순위화**

- 1차 상위 12개 후보를 의미 기반으로 다시 평가합니다.
- 최종 점수 = **규칙 점수 40% + AI 점수 60%**
- AI 호출이 실패하면 규칙 점수만으로 결과를 반환합니다.

---

## 기술 스택

| 영역 | 기술 |
|---|---|
| 언어 | Python |
| UI | Gradio, Custom CSS |
| 데이터 수집 | 경찰청 습득물 공공 API (공공데이터포털), requests, pandas |
| Vision | YOLOv8n (ultralytics), Azure OpenAI `gpt-4o-mini` |
| Speech | Azure Speech (STT / TTS, ko-KR) |
| OCR | Azure Document Intelligence (`prebuilt-layout`) |
| 매칭 | pandas, difflib, 동의어 사전, LLM 재순위화 |

---

## 프로젝트 구조

```
lost_found_ai/
├─ app.py              # Gradio UI 및 4가지 검색 핸들러
├─ main.py             # 경찰청 API 습득물 데이터 수집 (CSV 저장)
├─ matcher.py          # 규칙 기반 점수 + GPT 재순위화 (TOP 5)
├─ image_analyzer.py   # YOLO + GPT-4o-mini 이미지 분석
├─ speech_helper.py    # STT / 조건 추출 / TTS
├─ doc_analyzer.py     # 신고서 OCR + 조건 추출
├─ requirements.txt
├─ yolov8n.pt          # YOLO 가중치
├─ data/               # 수집 데이터(CSV), 생성된 음성 파일
└─ images/             # 테스트용 샘플 이미지
```

---

## 시작하기

### 1. 설치

```bash
git clone https://https://github.com/SEOYEON0511/ai-lost-and-found
cd https://https://github.com/SEOYEON0511/ai-lost-and-found

python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate

pip install -r requirements.txt
```

### 2. 환경 변수 설정

프로젝트 루트에 `.env` 파일을 만들고 값을 채웁니다. (**절대 깃허브에 올리지 마세요.**)

```env
# 경찰청 습득물 API (공공데이터포털)
POLICE_API_KEY=

# Azure OpenAI
AZURE_OPENAI_API_KEY=
AZURE_OPENAI_ENDPOINT=
AZURE_OPENAI_API_VERSION=2024-12-01-preview
AZURE_OPENAI_DEPLOYMENT=gpt-4o-mini

# Azure Speech
AZURE_SPEECH_KEY=
AZURE_SPEECH_REGION= eastus

# Azure Document Intelligence (비우면 Azure OpenAI 값을 사용)
AZURE_DOC_ENDPOINT=
AZURE_DOC_KEY=
```

### 3. 데이터 수집

```bash
python main.py
```

경찰청 습득물 API에서 최대 10,000건을 수집해 `data/found_items_detail.csv`로 저장합니다.
조회 기간은 `main.py`의 `START_YMD`, `END_YMD`에서 바꿀 수 있습니다.

### 4. 앱 실행

```bash
python app.py
```

브라우저가 자동으로 열립니다. (기본 주소: `http://127.0.0.1:7860`)

---

## 사용 예시

- **텍스트**: 물품 `무선 이어폰` / 색상 `흰색` / 장소 `서울역` / 날짜 선택
- **사진**: 분실물과 같은 모델의 사진을 올리면 AI가 특징을 분석해 검색
- **음성**: "인하대학교에서 검정색 카드 지갑을 잃어버렸어요"
- **신고서**: 분실물 신고서 PDF 또는 촬영 이미지를 업로드

---

## 참고 사항

- Azure OpenAI, Speech, Document Intelligence는 사용량에 따라 비용이 발생할 수 있습니다.
- 습득물 데이터는 경찰청 공공 데이터이며, 실제 인수 절차는 각 보관기관에 문의해야 합니다.
- 매칭 결과는 AI가 추정한 **유사도**이므로 최종 확인은 사진과 상세 설명을 직접 비교해 주세요.

---

## 향후 계획

- [ ] 정답 세트 기반 정량 평가 (Top-5 적중률)
- [ ] 임베딩 기반 검색 도입
- [ ] 습득물 데이터 자동 갱신 (스케줄링)

---

## 라이선스

MIT License.
