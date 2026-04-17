# Phase 2 구현 분석: Upstage OCR + LangChain 연동

> 작성일: 2026-04-17 | 기반: Upstage API 공식 문서 (context7 조사)

---

## 1. 핵심 결론 (TL;DR)

| 항목 | 결론 |
|------|------|
| **권장 API** | `information-extract` 모델 (Information Extraction API) |
| **이유** | `json_schema`로 스키마를 직접 지정 → 별도 파싱 불필요, 구조화 JSON 즉시 반환 |
| **PRD 명세와의 관계** | PRD의 "document-digitization-vision + LangChain Chain" 방식도 가능하나, Information Extraction이 더 안정적 |
| **LangChain 필요성** | Information Extraction API 직접 호출 시 LangChain 불필요. ChatUpstage 방식 사용 시 필요 |
| **파일 전처리** | 이미지: PIL → Base64 / PDF: pdf2image → 첫 페이지 이미지 → Base64 |

---

## 2. Upstage API 옵션 비교

### 2.1 세 가지 API 비교

| API | 엔드포인트 | 모델명 | 출력 | 영수증 파싱 적합도 |
|-----|-----------|--------|------|-----------------|
| Document OCR | `/v1/document-digitization` | `ocr` | 텍스트 블록 배열 (bounding box 포함) | ❌ 구조화 불가 |
| Document Parse | `/v1/document-digitization` | `document-parse` | HTML / Markdown / Plain Text | ⚠️ 2차 LLM 파싱 필요 |
| **Information Extraction** | `/v1/information-extraction` | `information-extract` | **JSON Schema 기반 구조화 JSON** | ✅ 최적 |

### 2.2 Document OCR API (부적합)

- 텍스트만 인식, 구조 없음
- 응답 예시:
  ```json
  {
    "output": [
      {"text": "이마트 강남점", "confidence": 0.95, "box": [100, 150, 300, 170]},
      {"text": "합계 10,300원", "confidence": 0.91, "box": [200, 400, 350, 420]}
    ]
  }
  ```
- 이후 별도 파싱 로직 필요 → 복잡도 증가

### 2.3 Information Extraction API (권장)

- **JSON Schema를 직접 정의**해서 원하는 필드만 추출
- `response_format`에 스키마 지정 → 구조화 JSON 즉시 반환
- 영수증 파싱에 특화된 정확도
- 지원 파일: JPEG, PNG, BMP, PDF, TIFF, HEIC, DOCX, PPTX, XLSX
- 최대 파일 크기: 50MB / 최대 100페이지

```python
# 핵심 요청 구조
client.chat.completions.create(
    model="information-extract",
    messages=[{
        "role": "user",
        "content": [{
            "type": "image_url",
            "image_url": {"url": f"data:application/octet-stream;base64,{base64_data}"}
        }]
    }],
    response_format={
        "type": "json_schema",
        "json_schema": {
            "name": "receipt_schema",
            "schema": { ... }  # 우리 스키마 정의
        }
    }
)
```

---

## 3. 구현 전략: 두 가지 접근법

### 접근법 A: Information Extraction API 직접 호출 (권장)

```
파일 수신
  → 전처리 (PIL / pdf2image → Base64)
  → OpenAI 호환 클라이언트로 information-extract 호출
  → json_schema 응답 → JSON 즉시 반환
  → UUID/timestamp 추가 → expenses.json 저장
```

**장점**
- 코드 단순 (LangChain 불필요)
- JSON 파싱 실패 위험 없음 (스키마 강제)
- 응답 속도 빠름

**단점**
- LangChain 활용 없음 (PRD 학습 목표와 다소 다름)

### 접근법 B: ChatUpstage + LangChain Chain (PRD 명세)

```
파일 수신
  → 전처리 (PIL / pdf2image → Base64)
  → ChatUpstage(model="solar-docvision-preview")
  → System Prompt: "JSON 형식으로만 응답"
  → LangChain JsonOutputParser
  → JSON 반환 → UUID/timestamp 추가 → expenses.json 저장
```

**장점**
- LangChain 오케스트레이션 실습 (포트폴리오 목적)
- 프롬프트로 세밀한 제어 가능

**단점**
- LLM이 JSON 형식을 어기는 경우 파싱 실패 위험
- JsonOutputParser 오류 처리 필요

---

## 4. 권장 구현: 하이브리드 전략

> **Phase 2에서는 Approach A (Information Extraction API)를 메인으로 구현하되,  
> `ChatUpstage` + LangChain Chain을 fallback 또는 선택지로 제공한다.**

이유: 1일 스프린트 내 안정적인 MVP 완성이 최우선.  
LangChain 연동은 서비스 코드 구조에 남기되, 핵심 파싱은 reliable한 방법 사용.

---

## 5. 파일 전처리 설계

### 5.1 이미지 파일 (JPG / PNG)

```python
import base64
from PIL import Image
import io

def image_to_base64(file_bytes: bytes, content_type: str) -> str:
    """이미지 바이트 → Base64 문자열"""
    # 필요 시 최대 크기 제한 (long edge 2048px)
    img = Image.open(io.BytesIO(file_bytes))
    if max(img.size) > 2048:
        img.thumbnail((2048, 2048), Image.LANCZOS)
        buf = io.BytesIO()
        fmt = "JPEG" if content_type == "image/jpeg" else "PNG"
        img.save(buf, format=fmt)
        file_bytes = buf.getvalue()
    return base64.b64encode(file_bytes).decode("utf-8")
```

### 5.2 PDF 파일

```python
from pdf2image import convert_from_bytes

def pdf_to_base64(file_bytes: bytes) -> str:
    """PDF 첫 페이지를 이미지로 변환 후 Base64"""
    images = convert_from_bytes(file_bytes, first_page=1, last_page=1, dpi=150)
    buf = io.BytesIO()
    images[0].save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")
```

> **주의**: Windows에서 pdf2image는 Poppler 필요.  
> 설치: `conda install -c conda-forge poppler` 또는 https://github.com/oschwartz10612/poppler-windows

### 5.3 통합 전처리 함수

```python
def preprocess_file(file_bytes: bytes, content_type: str) -> tuple[str, str]:
    """
    Returns: (base64_str, mime_type)
    """
    if content_type == "application/pdf":
        return pdf_to_base64(file_bytes), "image/jpeg"
    elif content_type in ("image/jpeg", "image/jpg"):
        return image_to_base64(file_bytes, content_type), "image/jpeg"
    elif content_type == "image/png":
        return image_to_base64(file_bytes, content_type), "image/png"
    else:
        raise ValueError(f"지원하지 않는 파일 형식: {content_type}")
```

---

## 6. OCR 서비스 구현 설계 (`ocr_service.py`)

### 6.1 Information Extraction API 버전 (권장)

```python
import os
import json
from openai import OpenAI
from .preprocessing import preprocess_file

UPSTAGE_BASE_URL = "https://api.upstage.ai/v1/information-extraction"

RECEIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "store_name":     {"type": "string",  "description": "가게(상호) 이름"},
        "receipt_date":   {"type": "string",  "description": "날짜 YYYY-MM-DD 형식"},
        "receipt_time":   {"type": ["string", "null"], "description": "시각 HH:MM 형식"},
        "category":       {"type": "string",  "description": "식료품|외식|교통|쇼핑|의료|기타"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name":        {"type": "string"},
                    "quantity":    {"type": "integer"},
                    "unit_price":  {"type": "integer"},
                    "total_price": {"type": "integer"}
                }
            }
        },
        "subtotal":       {"type": "integer"},
        "discount":       {"type": "integer"},
        "tax":            {"type": "integer"},
        "total_amount":   {"type": "integer", "description": "최종 결제 금액"},
        "payment_method": {"type": ["string", "null"], "description": "결제 수단"}
    },
    "required": ["store_name", "receipt_date", "items", "total_amount"]
}

def parse_receipt(file_bytes: bytes, content_type: str) -> dict:
    client = OpenAI(
        api_key=os.environ["UPSTAGE_API_KEY"],
        base_url=UPSTAGE_BASE_URL
    )
    
    base64_data, mime_type = preprocess_file(file_bytes, content_type)
    
    response = client.chat.completions.create(
        model="information-extract",
        messages=[{
            "role": "user",
            "content": [{
                "type": "image_url",
                "image_url": {"url": f"data:application/octet-stream;base64,{base64_data}"}
            }]
        }],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "receipt_schema", "schema": RECEIPT_SCHEMA}
        }
    )
    
    content = response.choices[0].message.content
    return json.loads(content)
```

### 6.2 ChatUpstage + LangChain 버전 (대안)

```python
from langchain_upstage import ChatUpstage
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.output_parsers import JsonOutputParser

SYSTEM_PROMPT = """당신은 영수증 OCR 전문가입니다.
이미지에서 아래 JSON 형식으로만 응답하세요. 다른 텍스트는 포함하지 마세요.

{
  "store_name": "string",
  "receipt_date": "YYYY-MM-DD",
  "receipt_time": "HH:MM or null",
  "category": "식료품|외식|교통|쇼핑|의료|기타",
  "items": [{"name": "string", "quantity": int, "unit_price": int, "total_price": int}],
  "subtotal": int,
  "discount": int,
  "tax": int,
  "total_amount": int,
  "payment_method": "string or null"
}"""

def parse_receipt_langchain(file_bytes: bytes, content_type: str) -> dict:
    base64_data, mime_type = preprocess_file(file_bytes, content_type)
    
    llm = ChatUpstage(
        upstage_api_key=os.environ["UPSTAGE_API_KEY"],  # api_key 아님
        model_name="solar-docvision-preview"             # model 아님
    )
    parser = JsonOutputParser()
    chain = llm | parser
    
    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=[{
            "type": "image_url",
            "image_url": {"url": f"data:{mime_type};base64,{base64_data}"}
        }])
    ]
    
    return chain.invoke(messages)
```

---

## 7. Storage 서비스 설계 (`storage_service.py`)

```python
import json
import uuid
import os
from datetime import datetime, timezone
from pathlib import Path

DATA_FILE = Path(os.environ.get(
    "DATA_FILE_PATH",
    Path(__file__).parent.parent / "data" / "expenses.json"  # backend/data/expenses.json
))

def load_expenses() -> list:
    if not DATA_FILE.exists():
        return []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_expenses(data: list) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def append_expense(item: dict) -> dict:
    item["id"] = str(uuid.uuid4())
    item["created_at"] = datetime.now(timezone.utc).isoformat()
    expenses = load_expenses()
    expenses.append(item)
    save_expenses(expenses)
    return item
```

---

## 8. Upload 라우터 설계 (`upload.py`)

```python
from fastapi import APIRouter, UploadFile, File, HTTPException
from services.ocr_service import parse_receipt
from services.storage_service import append_expense

router = APIRouter()

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "application/pdf"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB

@router.post("/upload")
async def upload_receipt(file: UploadFile = File(...)):
    # 1. 파일 형식 검증
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(400, f"지원하지 않는 파일 형식: {file.content_type}")
    
    # 2. 파일 크기 검증
    file_bytes = await file.read()
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(400, "파일 크기는 10MB 이하여야 합니다.")
    
    # 3. OCR 파싱
    try:
        parsed = parse_receipt(file_bytes, file.content_type)
    except Exception as e:
        raise HTTPException(500, f"OCR 파싱 실패: {str(e)}")
    
    # 4. 이미지 저장 경로 기록
    parsed["raw_image_path"] = f"uploads/{file.filename}"
    
    # 5. expenses.json에 저장하지 않고 파싱 결과만 반환
    #    (저장은 프론트에서 확인/수정 후 POST /api/expenses 별도 호출)
    return parsed
```

> **설계 결정**: `/api/upload`는 OCR 파싱만 수행하고 저장하지 않음.  
> 사용자가 ParsePreview에서 확인/수정 후 "저장" 클릭 시 `POST /api/expenses`로 저장 요청.
>
> ⚠️ **PRD API 명세 불일치**: PRD에는 `POST /api/expenses`가 없고 `GET / DELETE / PUT`만 명시됨.  
> 두 가지 선택지:
> - **A안 (권장)**: `POST /api/expenses` 엔드포인트 추가 — UI 흐름(파싱→확인→저장)에 자연스러움
> - **B안**: `POST /api/upload`가 OCR 파싱 + 저장 동시 처리 — ParsePreview 수정 반영 불가
>
> **→ A안으로 구현하고, `expenses.py` 라우터에 `POST /api/expenses` 추가 필요.**

---

## 9. 구현 주의사항

### 9.1 Poppler (pdf2image 의존성)

Windows에서 PDF 변환 시 Poppler 바이너리 필요.

```bash
# Windows: 수동 설치 후 PATH 등록
# https://github.com/oschwartz10612/poppler-windows/releases

# 또는 conda
conda install -c conda-forge poppler
```

PDF 미지원 환경 fallback: PDF 업로드 시 400 오류 + 안내 메시지 반환.

### 9.2 Information Extraction API base_url

```python
# 중요: base_url은 endpoint 경로 포함
base_url = "https://api.upstage.ai/v1/information-extraction"
# NOT "https://api.upstage.ai/v1"
```

### 9.3 enhanced 모드 (복잡한 영수증)

OCR 정확도가 낮은 경우 `extra_body={"mode": "enhanced"}` 옵션 사용.  
추가 비용 발생하므로 기본값은 standard(default).

### 9.4 날짜/금액 필드 타입 안전성

LLM이 날짜를 `"2025.07.15"` 형식으로 반환하거나 금액에 쉼표(`,`) 포함 가능.  
Storage 저장 전 정규화 필요:

```python
from datetime import datetime

def normalize_date(date_str: str) -> str:
    for fmt in ["%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d", "%Y%m%d"]:
        try:
            return datetime.strptime(date_str, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    return date_str  # 정규화 실패 시 원본 반환

def normalize_amount(amount) -> int:
    if isinstance(amount, str):
        return int(amount.replace(",", "").replace("원", "").strip())
    return int(amount) if amount else 0
```

### 9.5 Vercel 환경에서의 파일 경로

```python
# Vercel 서버리스에서는 /tmp만 쓰기 가능
DATA_FILE = Path("/tmp/expenses.json") if os.environ.get("VERCEL") else Path("data/expenses.json")
```

---

## 10. 구현 순서 (Phase 2)

```
Step 1. backend/services/storage_service.py 구현
  - load_expenses(), save_expenses(), append_expense()

Step 2. backend/services/preprocessing.py 구현
  - image_to_base64(), pdf_to_base64(), preprocess_file()

Step 3. backend/services/ocr_service.py 구현
  - Information Extraction API 클라이언트 설정
  - RECEIPT_SCHEMA 정의
  - parse_receipt() 함수

Step 4. backend/routers/upload.py 구현
  - POST /api/upload 엔드포인트
  - 파일 검증 + OCR 호출 + 결과 반환

Step 5. 로컬 테스트
  - images/ 폴더의 샘플 영수증으로 curl 테스트
  - PDF 지원 여부 확인 (Poppler 설치 상태에 따라)
```

---

## 11. 참고 자료

| 자료 | URL |
|------|-----|
| Upstage Information Extraction API | https://console.upstage.ai/docs/capabilities/extract/universal-extraction |
| Upstage Document OCR API | https://console.upstage.ai/docs/capabilities/document-digitization/document-ocr |
| Upstage Document Parse API | https://console.upstage.ai/docs/capabilities/digitize/api-quickstart |
| LangChain Image Input 가이드 | https://docs.langchain.com/oss/python/langchain/messages |
| poppler-windows 릴리스 | https://github.com/oschwartz10612/poppler-windows/releases |
