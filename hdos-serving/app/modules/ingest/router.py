"""Endpoint nhận dữ liệu Dimension do bên thứ ba bắn sang → raw zone.

Bên thứ ba POST một lô bản ghi, mỗi lần gọi = một file mới trong
`s3://hdos-warehouse/hdos-raw/<ten_bang>/`.

    curl -X POST http://<host>:8000/api/v1/ingest/dim_phong_ban \
         -H 'Content-Type: application/json' -H 'X-API-Key: <key>' \
         -d '{"rows":[{"ma_phong_ban":"PB01","ten_phong_ban":"Khoa Nội"}]}'

Cũng chấp nhận body là mảng trần `[{...}, {...}]` cho bên nào gửi kiểu đó.
"""

import os

from fastapi import APIRouter, Body, Header, HTTPException
from pydantic import BaseModel, Field, ValidationError

from . import silver, storage
from .schemas import FACT_TABLES, INGEST_TABLES, table_fields

router = APIRouter(prefix="/api/v1/ingest", tags=["Ingest · Dimension (bên thứ ba)"])

# Batch quá lớn thì bên gửi nên chia nhỏ — giữ file raw ở kích thước đọc được.
MAX_ROWS = int(os.environ.get("INGEST_MAX_ROWS", "50000"))


class IngestRequest(BaseModel):
    rows: list[dict] = Field(..., description="Danh sách bản ghi của bảng dimension")
    source: str | None = Field(
        None, description="Tên hệ thống gửi (ghi kèm vào raw để truy vết)"
    )


def check_api_key(x_api_key: str | None):
    """Bảo vệ endpoint GHI bằng shared key.

    Nếu INGEST_API_KEY chưa set thì để mở (tiện dev/local). TRÊN PRODUCTION PHẢI
    SET — không có nó thì ai cũng ghi được vào raw zone.
    """
    expected = os.environ.get("INGEST_API_KEY")
    if expected and x_api_key != expected:
        raise HTTPException(401, "X-API-Key không hợp lệ hoặc thiếu")


def resolve_table(table: str):
    model = INGEST_TABLES.get(table)
    if model is None:
        raise HTTPException(
            404,
            f"Bảng '{table}' không được hỗ trợ. Hợp lệ: {', '.join(INGEST_TABLES)}",
        )
    return model


@router.get("/tables")
def tables():
    """Danh mục bảng + trường bắt buộc — bên thứ ba tự tra trước khi tích hợp."""
    return [
        {
            "table": name,
            "kind": "fact" if name in FACT_TABLES else "dimension",
            "fields": table_fields(model),
            "endpoint": f"/api/v1/ingest/{name}",
        }
        for name, model in INGEST_TABLES.items()
    ]


@router.post("/{table}", status_code=201)
def ingest(
    table: str,
    payload: IngestRequest | list[dict] = Body(...),
    x_api_key: str | None = Header(None, alias="X-API-Key"),
):
    """Nhận một lô bản ghi và ghi thành 1 object NDJSON trong raw zone."""
    check_api_key(x_api_key)
    model = resolve_table(table)

    rows = payload if isinstance(payload, list) else payload.rows
    source = None if isinstance(payload, list) else payload.source

    if not rows:
        raise HTTPException(400, "Body rỗng — cần ít nhất 1 bản ghi")
    if len(rows) > MAX_ROWS:
        raise HTTPException(413, f"Lô {len(rows)} dòng vượt giới hạn {MAX_ROWS}, hãy chia nhỏ")

    # All-or-nothing: 1 dòng sai là reject cả lô, để file raw không lẫn bản ghi hỏng.
    errors = []
    for i, row in enumerate(rows):
        try:
            model.model_validate(row)
        except ValidationError as e:
            errors.append({"row": i, "errors": e.errors(include_url=False)})
        if len(errors) >= 10:      # đủ để bên gửi sửa, khỏi trả về hàng nghìn lỗi
            break
    if errors:
        raise HTTPException(422, {"message": f"{len(errors)}+ dòng không hợp lệ", "details": errors})

    try:
        result = storage.write_batch(table, rows, source=source)
    except Exception as e:                       # MinIO down / sai credential / thiếu bucket
        raise HTTPException(502, f"Ghi raw zone thất bại: {e}") from e

    # Ngay sau khi raw ghi xong, đẩy tiếp sang iceberg.hdos_silver.<table> (Parquet
    # có kiểu) để query được luôn từ Trino/M01. BEST-EFFORT: silver hỏng KHÔNG làm
    # hỏng request — raw đã vào là nguồn sự thật, replay lại silver từ raw được.
    if os.environ.get("INGEST_SILVER_ENABLED", "1") == "1":
        try:
            silver_result = silver.upsert_batch(table, rows, meta={
                "_ingested_at": result["ingested_at"],
                "_batch_id": result["batch_id"],
                "_source": source,
            })
        except Exception as e:                   # catalog down / lệch schema / commit fail
            print(f"[ingest] silver lỗi (raw vẫn OK): {e}")
            silver_result = {"status": "error", "detail": str(e)[:500]}
    else:
        silver_result = {"status": "disabled"}

    return {"status": "ok", "table": table, **result, "silver": silver_result}


@router.get("/{table}/batches")
def batches(table: str, limit: int = 50):
    """Các lô đã nhận của một bảng (mới nhất trước) — dùng để đối soát với bên gửi."""
    resolve_table(table)
    try:
        return storage.list_batches(table, limit=limit)
    except Exception as e:
        raise HTTPException(502, f"Không đọc được raw zone: {e}") from e
