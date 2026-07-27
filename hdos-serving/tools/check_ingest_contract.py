#!/usr/bin/env python3
"""Chốt chặn HỢP ĐỒNG INGEST với bên dựng DAG — chạy TRƯỚC KHI MERGE.

Bên kia đọc `GET /api/v1/ingest/tables` lúc CHẠY để lấy khoá tự nhiên và tập cột,
nhờ vậy bảng mới của ta tự chảy hết bronze → silver → _latest bên họ mà không ai
phải sửa DAG. Đổi lại, ta cam kết 4 điều — và phần lớn phụ thuộc vào việc người sửa
code CÓ NHỚ hay không. Trí nhớ thì sớm muộn cũng hỏng, nên script này biến cam kết
thành thứ máy kiểm được:

  1. BẢNG MỚI PHẢI KHAI ĐỦ 2 CHỖ — `schemas.py` (INGEST_TABLES) và `silver.py`
     (TABLE_SPECS). Thiếu TABLE_SPECS thì registry trả `key: null`, silver bỏ qua
     bảng đó (`status: "skipped"`), và bên kia có lịch sử nhưng KHÔNG có bảng
     `_latest` — mất hẳn current-state mà không có lỗi nào báo.

  2. `/tables` PHẢI LUÔN PHƠI `key` · `key_parts` · `fields` · `types`. Bỏ trường
     nào là bên kia mất tự động hoá, quay lại khai tay đúng thứ ta vừa bỏ công gỡ.

  3. THÊM CỘT: tự do, hai bên tự `ALTER ADD`.
     ĐỔI TÊN / XOÁ CỘT / ĐỔI KIỂU CỘT: bên kia phải rebuild. Không báo trước thì
     `_latest` hoặc hash lệch ÂM THẦM. Script so với bản chụp hợp đồng đã commit
     (`contract/ingest_tables.json`) nên loại thay đổi này KHÔNG lọt qua được.

  4. KIỂU KHAI Ở `schemas.py` PHẢI KHỚP `silver.TABLE_SPECS`. Hai tầng cùng mô tả
     một cột; lệch nhau thì raw và silver mang hai kiểu khác nhau mà không tầng nào
     báo lỗi, vì silver tự ép lần nữa.

ĐIỀU 3 (phần kiểu) VÀ ĐIỀU 4 THÊM 27/07/2026, sau khi mất ~10.500 dòng mỗi chu kỳ:
payload đổi từ kiểu nguyên bản (`1`, `true`) sang chuỗi hết (`"1"`, `"true"`) do bộ
seed chuyển sang đọc CSV. TẬP CỘT KHÔNG ĐỔI một chữ, nên chốt chặn này — lúc đó chỉ
canh tên cột — báo xanh suốt. Phía lake đọc JSON bằng schema tường minh + PERMISSIVE
nên lệch kiểu một cột là mất NGUYÊN DÒNG vào `_corrupt_record`: không exception, DAG
báo ok=31 fail=0, audit báo "clean", mà không dòng nào chảy qua.

Bài học đã đóng thành luật ở đây: hợp đồng dữ liệu mà chỉ hứa TÊN CỘT thì cái vỡ
được sẽ là KIỂU, và nó vỡ im lặng.

Dùng:
    python tools/check_ingest_contract.py            # kiểm, khác bản chụp là fail
    python tools/check_ingest_contract.py --update   # CHỈ chạy sau khi đã báo bên kia

Quy trình khi cần đổi tên/xoá cột:
    báo bên DAG → họ xác nhận → sửa code → `--update` → commit CẢ code lẫn bản chụp.
`--update` không phải nút "làm cho hết đỏ": bản chụp là bằng chứng hai bên đã thống
nhất, sửa nó mà chưa báo thì chốt chặn này thành vô nghĩa.
"""

import argparse
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "contract" / "ingest_tables.json"
sys.path.insert(0, str(ROOT))

# `silver.py` import pyarrow chỉ để khai KIỂU cột trong TABLE_SPECS. Ở đây ta chỉ
# đọc TÊN cột và khoá, không đụng tới kiểu, nên khi thiếu pyarrow thì thay bằng stub
# thay vì bắt cài cả bộ. Nhờ vậy chốt chặn chạy được ở máy dev (venv không có
# pyarrow) chứ không chỉ trong container — một cái guard phải chạy được TRƯỚC khi
# push mới có tác dụng.
try:
    import pyarrow  # noqa: F401
except ImportError:
    _pa = types.ModuleType("pyarrow")
    for _n in ("string", "bool_", "int32", "int64", "float64", "date32"):
        setattr(_pa, _n, (lambda n: lambda: n)(_n))
    _pa.timestamp = lambda u: f"timestamp[{u}]"
    _pa.field = lambda *a, **k: None
    _pa.schema = lambda *a, **k: None
    sys.modules["pyarrow"] = _pa

from app.modules.ingest import silver  # noqa: E402
from app.modules.ingest.router import tables as build_tables  # noqa: E402
from app.modules.ingest.schemas import INGEST_TABLES, table_types  # noqa: E402

# 4 trường bên kia đọc live. Đây là hợp đồng, không phải chi tiết cài đặt.
#
# `types` thêm 27/07/2026 sau sự cố mất ~10.500 dòng/chu kỳ: payload đổi từ kiểu
# nguyên bản sang chuỗi hết, TẬP CỘT KHÔNG ĐỔI, nên chốt chặn này — lúc đó chỉ
# canh cột — báo xanh suốt trong khi phía lake loại sạch mọi dòng vào
# `_corrupt_record`. Một hợp đồng chỉ hứa tên cột thì không phải hợp đồng dữ liệu.
BAT_BUOC = ("key", "key_parts", "fields", "types")

# Converter bên silver ⇔ tên kiểu JSON mà schemas khai. `_date`/`_ts` nhận chuỗi
# ISO-8601 từ raw rồi mới parse, nên phía raw chúng là "string".
_CONV_JSON = {
    silver._str: "string",
    silver._int: "int",
    silver._bool: "bool",
    silver._float: "float",
    silver._date: "string",
    silver._ts: "string",
}


def hop_dong() -> dict:
    """Hợp đồng hiện tại, dựng từ CHÍNH hàm phục vụ endpoint /tables.

    Gọi thẳng `router.tables()` chứ không dựng lại từ TABLE_SPECS: nếu ai đó sửa
    endpoint mà quên TABLE_SPECS (hoặc ngược lại), kiểm bằng bản dựng lại sẽ không
    thấy gì. Phải soi đúng cái bên kia thật sự nhận được.
    """
    # `.get()` sẽ biến trường VẮNG MẶT thành None, không phân biệt được với trường
    # có mặt mà giá trị null (key_parts của bảng khoá đơn đúng là null). Điều 2 nói
    # về sự CÓ MẶT của trường, nên phải đọc bằng `in` trên dòng gốc.
    return {
        r["table"]: {f: r[f] for f in BAT_BUOC if f in r}
        for r in build_tables()
    }


def kiem_dieu_1_va_2(hd: dict) -> list[str]:
    loi = []
    for ten, r in sorted(hd.items()):
        thieu = [f for f in BAT_BUOC if f not in r]
        if thieu:
            loi.append(f"[điều 2] {ten}: /tables không còn phơi {thieu}")
            continue
        if r["key"] is None:
            loi.append(
                f"[điều 1] {ten}: chưa khai trong TABLE_SPECS (silver.py) ⇒ registry trả "
                f"key=null ⇒ silver bỏ qua bảng này, bên DAG mất bảng _latest")
            continue
        if not r["fields"]:
            loi.append(f"[điều 2] {ten}: fields rỗng — bên kia không chốt được tập cột")
        # Khoá phải TRỎ VÀO thứ có thật, không thì bên kia khử trùng theo cột không tồn tại.
        if r["key_parts"]:
            thieu_part = [c for c in r["key_parts"] if c not in r["fields"]]
            if thieu_part:
                loi.append(f"[điều 2] {ten}: key_parts {thieu_part} không có trong fields")
        elif r["key"] not in r["fields"]:
            loi.append(
                f"[điều 2] {ten}: key '{r['key']}' không có trong fields — bên gửi không "
                f"biết phải điền cột nào, mà bảng này lại không khai key_parts")
    return loi


def kiem_dieu_3(hd: dict, cu: dict) -> tuple[list[str], list[str]]:
    """So với bản chụp. Trả (lỗi phải báo trước, thay đổi lành tính)."""
    loi, lanh = [], []

    for ten in sorted(set(cu) - set(hd)):
        loi.append(f"[điều 3] XOÁ BẢNG '{ten}' — bên DAG phải rebuild, báo trước đã chứ?")
    for ten in sorted(set(hd) - set(cu)):
        lanh.append(f"+ bảng mới: {ten}")

    for ten in sorted(set(hd) & set(cu)):
        moi, xua = hd[ten], cu[ten]
        # Điều 2 đã bắt trường vắng mặt rồi; ở đây bỏ qua để không đổ thêm lỗi thứ cấp
        # gây nhiễu — người sửa chỉ cần đọc một thông điệp đúng nguyên nhân.
        if any(f not in moi for f in BAT_BUOC):
            continue
        if moi["key"] != xua["key"]:
            loi.append(f"[điều 3] {ten}: ĐỔI KHOÁ '{xua['key']}' → '{moi['key']}' — "
                       f"bên DAG khử trùng theo khoá này, đổi là hash lệch âm thầm")
        if (moi["key_parts"] or None) != (xua["key_parts"] or None):
            loi.append(f"[điều 3] {ten}: đổi key_parts {xua['key_parts']} → {moi['key_parts']}")

        bo = [c for c in xua["fields"] if c not in moi["fields"]]
        them = [c for c in moi["fields"] if c not in xua["fields"]]
        if bo:
            # Đổi tên nhìn từ đây = 1 cột mất + 1 cột thêm. Gộp chung một thông điệp
            # vì cách xử lý bên kia giống nhau: rebuild _latest.
            goi_y = f" (có thể là đổi tên thành {them})" if them else ""
            loi.append(f"[điều 3] {ten}: MẤT CỘT {bo}{goi_y} — bên DAG phải rebuild _latest")
        elif them:
            lanh.append(f"+ {ten}: thêm cột {them}")

        # ĐỔI KIỂU LÀ VỠ HỢP ĐỒNG, ngang với mất cột — nặng hơn nữa là nó hỏng IM
        # LẶNG. Mất cột thì bên kia được một lỗi để đọc; đổi kiểu thì Spark bên họ
        # đọc JSON với schema tường minh + PERMISSIVE sẽ đẩy TRỌN dòng vào
        # `_corrupt_record`, không exception, DAG vẫn ok=31 fail=0. Bản chụp cũ có
        # thể chưa có `types` (chụp trước 27/07/2026) — khi đó bỏ qua, lần `--update`
        # kế tiếp sẽ chốt lại.
        for c, kieu_moi in sorted(moi["types"].items()):
            kieu_cu = (xua.get("types") or {}).get(c)
            if kieu_cu is not None and kieu_cu != kieu_moi:
                loi.append(
                    f"[điều 3] {ten}.{c}: ĐỔI KIỂU {kieu_cu} → {kieu_moi} — bên DAG "
                    f"đã ghim kiểu bronze theo {kieu_cu}, lệch kiểu là MẤT NGUYÊN DÒNG "
                    f"vào _corrupt_record chứ không phải NULL một ô")

    return loi, lanh


def kiem_dieu_4() -> list[str]:
    """Kiểu khai trong schemas.py phải KHỚP converter trong silver.TABLE_SPECS.

    Hai file này mô tả cùng một cột ở hai tầng: schemas quyết định kiểu ghi xuống
    raw (qua `model_dump`), silver quyết định kiểu cột Iceberg. Lệch nhau thì raw
    và silver mang hai kiểu khác nhau cho cùng một cột — và vì silver tự ép lần
    nữa nên nó KHÔNG bao giờ báo lỗi, chỉ âm thầm cho ra dữ liệu khác.

    Đây không phải rủi ro giả định: lúc bỏ union `int | str` (27/07/2026) đã lòi ra
    đúng một chỗ như vậy — `dim_tt_thanh_toan.ma_tt_thanh_toan` khai `str | int`
    trong khi silver khai `pa.int32()` và `fact_kham_chua_benh` khai `int | str`
    cho CÙNG cột đó. Union che được suốt vì cả hai dạng đều lọt validate.
    """
    loi = []
    for ten, model in sorted(INGEST_TABLES.items()):
        spec = silver.TABLE_SPECS.get(ten)
        if spec is None:                 # điều 1 đã báo bảng thiếu TABLE_SPECS rồi
            continue
        muon = {c: _CONV_JSON.get(fn) for c, _t, fn in spec["cols"]}
        for c, kieu in sorted(table_types(model).items()):
            if c not in muon:            # cột chỉ có ở raw, silver không lấy — hợp lệ
                continue
            if muon[c] is None:
                loi.append(f"[điều 4] {ten}.{c}: silver dùng converter lạ, chưa map "
                           f"trong _CONV_JSON")
            elif muon[c] != kieu:
                loi.append(f"[điều 4] {ten}.{c}: schemas khai '{kieu}' nhưng silver "
                           f"khai '{muon[c]}' — hai tầng lệch kiểu cho cùng một cột")
    return loi


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true",
                    help="ghi lại bản chụp — CHỈ dùng sau khi đã báo bên DAG")
    a = ap.parse_args()

    hd = hop_dong()
    loi = kiem_dieu_1_va_2(hd) + kiem_dieu_4()
    print(f"{len(hd)} bảng trong registry")

    if a.update:
        if loi:
            print("\nKHÔNG ghi bản chụp — điều 1/2/4 đang hỏng, sửa trước đã:")
            for x in loi:
                print("  -", x)
            return 1
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT.write_text(json.dumps(hd, ensure_ascii=False, indent=2,
                                       sort_keys=True) + "\n", encoding="utf-8")
        print(f"Đã ghi bản chụp: {SNAPSHOT.relative_to(ROOT)}")
        print("Nhớ commit CẢ code lẫn bản chụp trong cùng một commit.")
        return 0

    if not SNAPSHOT.exists():
        print(f"Chưa có bản chụp {SNAPSHOT.relative_to(ROOT)} — tạo bằng --update")
        return 1

    cu = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    loi_3, lanh = kiem_dieu_3(hd, cu)
    loi += loi_3

    for x in lanh:
        print("  " + x)
    if lanh:
        print("  (thay đổi lành tính — bên DAG tự ALTER ADD, không cần báo)")

    if loi:
        print("\nHỢP ĐỒNG VỠ:")
        for x in loi:
            print("  -", x)
        print("\nSửa code, HOẶC nếu đây là thay đổi đã thống nhất với bên DAG thì chạy")
        print("  python tools/check_ingest_contract.py --update")
        print("rồi commit cả hai.")
        return 1

    print("\nHỢP ĐỒNG NGUYÊN VẸN" + (" (có thay đổi lành tính, chạy --update để chốt lại)"
                                     if lanh else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
