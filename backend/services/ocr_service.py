import base64
import io
import json
import os

from openai import OpenAI
from PIL import Image

UPSTAGE_BASE_URL = "https://api.upstage.ai/v1/information-extraction"

RECEIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "store_name": {
            "type": "string",
            "description": "가게(상호) 이름"
        },
        "receipt_date": {
            "type": "string",
            "description": "영수증 날짜, YYYY-MM-DD 형식"
        },
        "receipt_time": {
            "type": "string",
            "description": "영수증 시각, HH:MM 형식. 없으면 빈 문자열"
        },
        "category": {
            "type": "string",
            "description": "지출 카테고리: 식료품, 외식, 교통, 쇼핑, 의료, 기타 중 하나"
        },
        "items": {
            "type": "array",
            "description": "품목 목록",
            "items": {
                "type": "object",
                "properties": {
                    "name":        {"type": "string",  "description": "품목명"},
                    "quantity":    {"type": "integer", "description": "수량"},
                    "unit_price":  {"type": "integer", "description": "단가(원)"},
                    "total_price": {"type": "integer", "description": "품목 합계(원)"}
                }
            }
        },
        "subtotal":       {"type": "integer", "description": "소계(원)"},
        "discount":       {"type": "integer", "description": "할인 금액(원)"},
        "tax":            {"type": "integer", "description": "세금(원)"},
        "total_amount":   {"type": "integer", "description": "최종 결제 금액(원)"},
        "payment_method": {"type": "string",  "description": "결제 수단. 없으면 빈 문자열"}
    },
    "required": ["store_name", "receipt_date", "items", "total_amount"]
}


def _image_to_base64(file_bytes: bytes, content_type: str) -> bytes:
    """이미지를 최대 2048px로 리사이즈 후 원본 바이트 반환"""
    img = Image.open(io.BytesIO(file_bytes))
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    if max(img.size) > 2048:
        img.thumbnail((2048, 2048), Image.LANCZOS)
        buf = io.BytesIO()
        fmt = "JPEG" if content_type in ("image/jpeg", "image/jpg") else "PNG"
        img.save(buf, format=fmt)
        return buf.getvalue()
    return file_bytes


def _pdf_to_base64(file_bytes: bytes) -> bytes:
    """PDF 첫 페이지 → JPEG 바이트 변환 (Poppler 필요)"""
    try:
        from pdf2image import convert_from_bytes
    except ImportError:
        raise RuntimeError("pdf2image 패키지가 없습니다: pip install pdf2image")

    images = convert_from_bytes(file_bytes, first_page=1, last_page=1, dpi=150)
    buf = io.BytesIO()
    images[0].save(buf, format="JPEG")
    return buf.getvalue()


def _preprocess(file_bytes: bytes, content_type: str) -> str:
    """파일 → Base64 인코딩 문자열 반환"""
    if content_type == "application/pdf":
        processed = _pdf_to_base64(file_bytes)
    elif content_type in ("image/jpeg", "image/jpg", "image/png"):
        processed = _image_to_base64(file_bytes, content_type)
    else:
        raise ValueError(f"지원하지 않는 파일 형식: {content_type}")
    return base64.b64encode(processed).decode("utf-8")


def _normalize(parsed: dict) -> dict:
    """날짜 형식 및 금액 타입 정규화"""
    from datetime import datetime

    date_str = parsed.get("receipt_date", "")
    for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            parsed["receipt_date"] = datetime.strptime(date_str, fmt).strftime("%Y-%m-%d")
            break
        except (ValueError, TypeError):
            continue

    int_fields = ["subtotal", "discount", "tax", "total_amount"]
    for field in int_fields:
        val = parsed.get(field)
        if isinstance(val, str):
            parsed[field] = int(val.replace(",", "").replace("원", "").strip() or 0)
        elif val is None:
            parsed[field] = 0

    for item in parsed.get("items", []):
        for key in ("quantity", "unit_price", "total_price"):
            val = item.get(key)
            if isinstance(val, str):
                item[key] = int(val.replace(",", "").replace("원", "").strip() or 0)
            elif val is None:
                item[key] = 0

    return parsed


def parse_receipt(file_bytes: bytes, content_type: str) -> dict:
    """영수증 이미지/PDF → 구조화 JSON"""
    api_key = os.environ.get("UPSTAGE_API_KEY")
    if not api_key:
        raise RuntimeError("UPSTAGE_API_KEY 환경변수가 설정되지 않았습니다.")

    base64_data = _preprocess(file_bytes, content_type)

    client = OpenAI(api_key=api_key, base_url=UPSTAGE_BASE_URL)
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
    parsed = json.loads(content)
    return _normalize(parsed)
