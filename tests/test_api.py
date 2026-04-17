#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Receipt Tracker API 테스트 스크립트
사전조건: uvicorn 서버가 실행 중이어야 합니다.

실행 방법:
  python tests/test_api.py
  python tests/test_api.py --base-url http://localhost:8000
  python tests/test_api.py --image images/01_emart.png
"""
import argparse
import io
import sys
from pathlib import Path

# Windows 터미널 UTF-8 출력 강제
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

try:
    import requests
except ImportError:
    print("requests 패키지 필요: uv pip install requests")
    sys.exit(1)

BASE_URL = "http://localhost:8000"
IMAGES_DIR = Path(__file__).parent.parent / "images"

PASS = "[PASS]"
FAIL = "[FAIL]"
INFO = "[INFO]"


def log(label: str, detail: str = ""):
    print(f"  {label}" + (f": {detail}" if detail else ""))


def test_health():
    print("\n[1] Health Check")
    r = requests.get(f"{BASE_URL}/")
    if r.status_code == 200 and r.json().get("status") == "ok":
        log(PASS, "서버 정상 응답")
        return True
    log(FAIL, f"status={r.status_code} body={r.text[:100]}")
    return False


def test_upload_invalid_format():
    print("\n[2] 잘못된 파일 형식 업로드 (GIF)")
    fake_gif = b"GIF89a" + b"\x00" * 100
    r = requests.post(
        f"{BASE_URL}/api/upload",
        files={"file": ("test.gif", fake_gif, "image/gif")}
    )
    if r.status_code == 400:
        log(PASS, f"400 반환: {r.json().get('detail', '')[:80]}")
        return True
    log(FAIL, f"status={r.status_code} (400 기대)")
    return False


def test_upload_large_file():
    print("\n[3] 10MB 초과 파일 업로드")
    large_bytes = b"\xff\xd8\xff" + b"\x00" * (11 * 1024 * 1024)
    r = requests.post(
        f"{BASE_URL}/api/upload",
        files={"file": ("large.jpg", large_bytes, "image/jpeg")}
    )
    if r.status_code == 400:
        log(PASS, f"400 반환: {r.json().get('detail', '')[:80]}")
        return True
    log(FAIL, f"status={r.status_code} (400 기대)")
    return False


def test_upload_receipt(image_path: Path):
    print(f"\n[4] 영수증 OCR 업로드: {image_path.name}")

    if not image_path.exists():
        log(FAIL, f"파일 없음: {image_path}")
        return False

    ext = image_path.suffix.lower()
    mime_map = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".pdf": "application/pdf"}
    mime = mime_map.get(ext, "application/octet-stream")

    with open(image_path, "rb") as f:
        r = requests.post(
            f"{BASE_URL}/api/upload",
            files={"file": (image_path.name, f, mime)},
            timeout=60
        )

    if r.status_code != 200:
        log(FAIL, f"status={r.status_code} body={r.text[:200]}")
        return False

    result = r.json()
    required = ["store_name", "receipt_date", "total_amount", "items"]
    missing = [k for k in required if k not in result]

    if missing:
        log(FAIL, f"필수 필드 누락: {missing}")
        return False

    log(PASS, "OCR 파싱 성공")
    log(INFO, f"가게명    : {result.get('store_name')}")
    log(INFO, f"날짜      : {result.get('receipt_date')}")
    log(INFO, f"합계      : {result.get('total_amount'):,}원")
    log(INFO, f"품목 수   : {len(result.get('items', []))}개")
    log(INFO, f"카테고리  : {result.get('category', '-')}")
    log(INFO, f"결제수단  : {result.get('payment_method', '-')}")
    return result


def test_save_expense(parsed: dict):
    print("\n[5] 지출 항목 저장 (POST /api/expenses)")
    r = requests.post(f"{BASE_URL}/api/expenses", json=parsed)
    if r.status_code == 201:
        saved = r.json()
        log(PASS, f"저장 성공, id={saved.get('id', '')[:8]}...")
        return saved
    log(FAIL, f"status={r.status_code} body={r.text[:200]}")
    return None


def test_get_expenses():
    print("\n[6] 지출 목록 조회 (GET /api/expenses)")
    r = requests.get(f"{BASE_URL}/api/expenses")
    if r.status_code == 200:
        items = r.json()
        log(PASS, f"{len(items)}건 조회")
        return items
    log(FAIL, f"status={r.status_code}")
    return None


def test_get_summary():
    print("\n[7] 통계 조회 (GET /api/summary)")
    r = requests.get(f"{BASE_URL}/api/summary")
    if r.status_code == 200:
        s = r.json()
        log(PASS, f"총 지출 {s.get('total_amount', 0):,}원 / 이번달 {s.get('this_month_amount', 0):,}원")
        return True
    log(FAIL, f"status={r.status_code}")
    return False


def test_delete_expense(expense_id: str):
    print(f"\n[8] 지출 항목 삭제 (DELETE /api/expenses/{expense_id[:8]}...)")
    r = requests.delete(f"{BASE_URL}/api/expenses/{expense_id}")
    if r.status_code == 200:
        log(PASS, "삭제 성공")
        return True
    log(FAIL, f"status={r.status_code}")
    return False


def test_delete_not_found():
    print("\n[9] 존재하지 않는 ID 삭제 (404 기대)")
    r = requests.delete(f"{BASE_URL}/api/expenses/nonexistent-id-12345")
    if r.status_code == 404:
        log(PASS, "404 반환")
        return True
    log(FAIL, f"status={r.status_code} (404 기대)")
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--image", default=str(IMAGES_DIR / "01_emart.png"))
    args = parser.parse_args()

    global BASE_URL
    BASE_URL = args.base_url.rstrip("/")

    print("=" * 55)
    print("  Receipt Tracker API 테스트")
    print(f"  대상: {BASE_URL}")
    print("=" * 55)

    results = []
    results.append(("Health Check", test_health()))
    results.append(("잘못된 형식 거부", test_upload_invalid_format()))
    results.append(("파일 크기 초과 거부", test_upload_large_file()))

    parsed = test_upload_receipt(Path(args.image))
    results.append(("OCR 업로드", bool(parsed)))

    saved = None
    if parsed:
        saved = test_save_expense(parsed)
        results.append(("지출 저장", bool(saved)))

    results.append(("목록 조회", bool(test_get_expenses())))
    results.append(("통계 조회", test_get_summary()))

    if saved:
        results.append(("삭제", test_delete_expense(saved["id"])))

    results.append(("존재하지 않는 ID 삭제", test_delete_not_found()))

    print("\n" + "=" * 55)
    passed = sum(1 for _, ok in results if ok)
    total = len(results)
    print(f"  결과: {passed}/{total} 통과")
    for name, ok in results:
        status = "✅" if ok else "❌"
        print(f"    {status} {name}")
    print("=" * 55)

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
