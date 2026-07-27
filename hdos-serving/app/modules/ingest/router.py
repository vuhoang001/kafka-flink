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
from .schemas import FACT_TABLES, INGEST_TABLES, table_fields, table_types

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
    """Danh mục bảng + trường bắt buộc + KHOÁ TỰ NHIÊN — bên thứ ba tự tra trước khi
    tích hợp, và pipeline phía họ đọc khoá lúc CHẠY thay vì chép tay.

    `key` / `key_parts` lấy thẳng từ `silver.TABLE_SPECS` — cùng cái mà máy upsert
    dùng để `overwrite(df, In(key, …))`. Nhờ vậy chỉ có MỘT nguồn sự thật về khoá:
    sửa TABLE_SPECS là bên kia thấy ngay ở lần gọi sau, không có bản sao nào để lệch.

    HAI CỘT KHOÁ, ĐỌC CẢ HAI — đừng chỉ đọc `key`:

      * `key`       — cột mà silver upsert theo. Bảng bình thường thì đây cũng chính
                      là cột bên gửi phải điền.
      * `key_parts` — KHÁC null khi `key` là cột TỔNG HỢP do phía ta tự sinh, không
                      có trong payload. Hiện chỉ `fact_pacs_storage`: PK nghiệp vụ là
                      GHÉP (date_key, time_key), máy upsert lại chỉ nhận khoá đơn nên
                      `_compose_key()` nối chúng thành `snapshot_key = "<date>_<time>"`.
                      Bên gửi KHÔNG gửi `snapshot_key`.

    Nên quy tắc cho bên tiêu thụ: **khoá nghiệp vụ = `key_parts` nếu có, ngược lại là
    `key`**. Chỉ đọc `key` thì với fact_pacs_storage sẽ đi khử trùng theo một cột
    không tồn tại trong dữ liệu họ cầm — hỏng im lặng, đúng kiểu drift mà việc phơi
    khoá ra đây sinh ra để chặn.

    `key = null` nghĩa là bảng CHƯA khai trong TABLE_SPECS: raw vẫn nhận được nhưng
    silver bỏ qua (`status: "skipped"`), nên không có bảng Iceberg nào để khử trùng.

    `types` — {cột: "string"|"int"|"bool"|"float"} — THÊM 27/07/2026, và nó là cột
    quan trọng nhất với bên dựng bronze. Đây là kiểu JSON mà raw zone ĐẢM BẢO ghi
    ra, không phải kiểu "được phép gửi": bên gửi bắn `"1"` hay `1` đều nhận, nhưng
    xuống raw luôn là `1`. Ai ghim schema bronze thì ghim theo ĐÂY, đọc lúc chạy —
    đừng suy kiểu từ lô payload đầu tiên nhìn thấy.

    Trước khi có trường này, `/tables` chỉ hứa TẬP CỘT chứ không hứa kiểu, nên bên
    tiêu thụ không còn cách nào khác ngoài đoán từ dữ liệu mẫu. Ngày 27/07/2026
    đúng chỗ trống đó làm mất ~10.500 dòng/chu kỳ: kiểu payload đổi (chuỗi hoá do
    seed đọc CSV), tập cột KHÔNG đổi, nên mọi chốt chặn canh cột đều báo xanh
    trong khi Spark phía lake đẩy trọn từng dòng vào `_corrupt_record`.
    """
    return [
        {
            "table": name,
            "kind": "fact" if name in FACT_TABLES else "dimension",
            "fields": table_fields(model),
            # Kiểu JSON của từng cột trong raw zone. Xem docstring `types` bên dưới.
            "types": table_types(model),
            # Khoá tự nhiên — nguồn sự thật là silver.TABLE_SPECS, không chép lại.
            "key": (spec := silver.TABLE_SPECS.get(name, {})).get("key"),
            "key_parts": list(spec["key_parts"]) if spec.get("key_parts") else None,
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
    #
    # GIỮ LẠI KẾT QUẢ VALIDATE, đừng vứt đi. Trước 27/07/2026 vòng này gọi
    # `model_validate(row)` rồi bỏ giá trị trả về, và bên dưới ghi `rows` — tức là
    # dict THÔ đúng như bên gửi bắn sang. Pydantic khi đó chỉ đóng vai người gác
    # cổng, không chuẩn hoá gì; mà cổng lại mở toang vì mọi cột khai union
    # `int | str`. Kết quả: `seed_reset.py` (đọc CSV ⇒ chuỗi hết) và `simulator.py`
    # (kiểu Python thật) cùng ghi vào một bảng raw hai shape khác nhau, và phía
    # lake mất trắng cả lô vào `_corrupt_record` mà không bên nào thấy lỗi.
    #
    # Nay `model_dump(mode="json")` của bản ĐÃ validate mới là thứ đi xuống raw.
    # Hai hệ quả cố ý, cần biết trước khi đọc file raw cũ và mới cạnh nhau:
    #   * Kiểu được ép về canonical (xem schemas.py) — `"1"` thành `1`, `"true"`
    #     thành `true`. Giá trị không đổi, chỉ kiểu.
    #   * Cột khai optional mà bên gửi KHÔNG bắn nay xuất hiện với giá trị `null`
    #     thay vì vắng mặt. Cố ý: tập cột của một bảng raw từ nay cố định, bên đọc
    #     không phải đoán "thiếu cột" hay "chưa gửi".
    # Cột lạ ngoài spec vẫn đi qua nguyên vẹn nhờ `extra="allow"`, và KHÔNG bị ép
    # kiểu — ta không biết kiểu canonical của chúng nên không có quyền đoán.
    errors, normalized = [], []
    for i, row in enumerate(rows):
        try:
            normalized.append(model.model_validate(row).model_dump(mode="json"))
        except ValidationError as e:
            errors.append({"row": i, "errors": e.errors(include_url=False)})
        if len(errors) >= 10:      # đủ để bên gửi sửa, khỏi trả về hàng nghìn lỗi
            break
    if errors:
        raise HTTPException(422, {"message": f"{len(errors)}+ dòng không hợp lệ", "details": errors})

    # Đếm ô bị đổi kiểu để đối soát với bên gửi: `coerced=0` nghĩa là họ đã bắn
    # đúng shape canonical, khác 0 là còn chỗ lệch — con số này là thứ trả lời được
    # câu "bên anh có sửa gì payload của em không?" mà không phải đi diff file raw.
    coerced = sum(
        1
        for src, dst in zip(rows, normalized)
        for k, v in dst.items()
        if k in src and type(src[k]) is not type(v)
    )

    try:
        result = storage.write_batch(table, normalized, source=source)
    except Exception as e:                       # MinIO down / sai credential / thiếu bucket
        raise HTTPException(502, f"Ghi raw zone thất bại: {e}") from e
    result["coerced"] = coerced

    # Ngay sau khi raw ghi xong, đẩy tiếp sang iceberg.hdos_silver.<table> (Parquet
    # có kiểu) để query được luôn từ Trino/M01. BEST-EFFORT: silver hỏng KHÔNG làm
    # hỏng request — raw đã vào là nguồn sự thật, replay lại silver từ raw được.
    if os.environ.get("INGEST_SILVER_ENABLED", "1") == "1":
        try:
            silver_result = silver.upsert_batch(table, normalized, meta={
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
