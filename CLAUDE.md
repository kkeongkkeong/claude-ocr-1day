# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 프로젝트 개요

AI 기반 영수증 OCR 지출 관리 웹앱. 영수증 이미지/PDF를 업로드하면 **Upstage Vision LLM**이 자동 파싱하여 구조화된 JSON으로 저장·조회할 수 있다. DB 없이 JSON 파일만 사용하는 경량 설계.

상세 명세: `프로그램개요서_영수증_지출관리앱.md`, `PRD_영수증_지출관리앱.md` 참고.

---

## 디렉토리 구조 (구현 목표)

```
claude_ocr_1day/
├── frontend/               # React + Vite + TailwindCSS
│   ├── src/
│   │   ├── pages/          # Dashboard, Upload, Detail
│   │   ├── components/     # 재사용 UI 컴포넌트
│   │   └── api/            # Axios API 클라이언트
│   ├── package.json
│   └── vite.config.js
├── backend/                # Python FastAPI
│   ├── main.py             # FastAPI 앱 진입점
│   ├── routers/            # API 라우터
│   ├── services/           # LangChain + Upstage 로직
│   ├── data/
│   │   └── expenses.json   # 지출 데이터 저장소
│   └── requirements.txt
├── vercel.json             # Vercel 라우팅 설정
├── images/                 # OCR 테스트용 영수증 샘플 이미지
└── .env                    # API 키 (UPSTAGE_API_KEY, VITE_API_BASE_URL)
```

---

## 개발 명령어

### 백엔드

```bash
# 최초 환경 설정 (Python 3.12 필요 — uv로 자동 설치)
uv python install 3.12
uv venv --python 3.12 venv
uv pip install --python venv/Scripts/python.exe -r backend/requirements.txt

# 개발 서버 실행 (프로젝트 루트에서)
venv/Scripts/uvicorn main:app --app-dir backend --reload --port 8000
```

> **주의**: Python 3.14는 일부 패키지 빌드 미지원. 반드시 Python 3.12 venv 사용.

### 프론트엔드

```bash
cd frontend
npm install
npm run dev        # 개발 서버 (Vite)
npm run build      # 프로덕션 빌드
```

### 환경변수 (`.env`)

```
UPSTAGE_API_KEY=your_upstage_key
VITE_API_BASE_URL=http://localhost:8000
```

---

## 기술 스택 및 핵심 의존성

| 계층 | 기술 |
|------|------|
| Frontend | React 18, Vite 5, TailwindCSS 3, Axios |
| Backend | FastAPI 0.111+, LangChain 0.2+, Pillow, pdf2image |
| OCR LLM | Upstage `document-digitization-vision` (ChatUpstage) |
| 저장소 | JSON 파일 (`expenses.json`) — DB 없음 |
| 배포 | Vercel (프론트 + 백엔드 서버리스) |

---

## API 엔드포인트

| 메서드 | URL | 설명 |
|--------|-----|------|
| `POST` | `/api/upload` | 영수증 업로드 + OCR 파싱 (multipart/form-data) |
| `GET` | `/api/expenses` | 지출 목록 조회 (`?from=&to=` 날짜 필터) |
| `DELETE` | `/api/expenses/{id}` | 지출 항목 삭제 |
| `PUT` | `/api/expenses/{id}` | 지출 항목 수정 |
| `GET` | `/api/summary` | 합계 통계 (`?month=`) |

---

## LangChain OCR 처리 흐름

```
파일 업로드
  → PIL / pdf2image → Base64 인코딩
  → ChatUpstage (Vision LLM) — System Prompt: "JSON 형식으로만 응답"
  → LangChain Output Parser → 구조화 JSON
  → expenses.json에 append 저장
```

---

## 데이터 스키마

```json
{
  "id": "uuid-v4",
  "created_at": "ISO-8601",
  "store_name": "string",
  "receipt_date": "YYYY-MM-DD",
  "receipt_time": "HH:MM",
  "category": "string",
  "items": [{"name", "quantity", "unit_price", "total_price"}],
  "subtotal": 0,
  "discount": 0,
  "tax": 0,
  "total_amount": 0,
  "payment_method": "string",
  "raw_image_path": "string"
}
```

---

## 아키텍처 제약 및 결정사항

- **DB 미사용**: `expenses.json` 파일 append 방식. Vercel 서버리스에서는 파일 영속성이 없으므로, MVP는 클라이언트 `localStorage` 병행 저장 또는 Railway/Render 등 일반 서버 배포 권장.
- **단일 사용자**: 인증 없음, 멀티유저 미지원.
- **지원 언어**: 한국어·영어 영수증만 지원.
- **테스트 이미지**: `images/` 디렉토리에 이마트, 스타벅스, CU, IKEA 등 실제 영수증 샘플과 PDF 포함. OCR 기능 검증에 활용.

## Commit & Push 필수 지침
- main branch commit 은 반드시 사용자의 동의를 받은 후 진행 해야 한다.
- main branch Push 는 반드시 사용자의 동의를 받은 후 진행 해야 한다.
- 이를 지키지 않으면 크게 혼난다.

