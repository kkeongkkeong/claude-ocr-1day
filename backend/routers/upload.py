from fastapi import APIRouter, File, HTTPException, UploadFile

from services.ocr_service import parse_receipt

router = APIRouter()

ALLOWED_TYPES = {"image/jpeg", "image/jpg", "image/png", "application/pdf"}
MAX_SIZE = 10 * 1024 * 1024  # 10MB


@router.post("/upload")
async def upload_receipt(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"지원하지 않는 파일 형식입니다: {file.content_type}. JPG, PNG, PDF만 허용됩니다."
        )

    file_bytes = await file.read()

    if len(file_bytes) > MAX_SIZE:
        raise HTTPException(
            status_code=400,
            detail="파일 크기는 10MB 이하여야 합니다."
        )

    try:
        result = parse_receipt(file_bytes, file.content_type)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR 파싱 실패: {str(e)}")

    result["raw_image_path"] = f"uploads/{file.filename}"
    return result
