"""Business logic /revenue-daily — doanh thu theo ngày, lọc khoảng ngày + sắp xếp.

Lọc và cắt trang tại chỗ (kỳ mart ~115 ngày, rẻ). So sánh khoảng ngày bằng chuỗi
'YYYY-MM-DD': với định dạng ISO thì so chuỗi ĐÚNG BẰNG so ngày, không cần parse.

Dòng THIẾU ngày bị loại khi có bất kỳ mốc nào — không để nó lọt qua `<= den_ngay`
nhưng bị chặn bởi `>= tu_ngay`, vì như thế cùng một dòng lúc ẩn lúc hiện tuỳ người
dùng kéo đầu nào của RangePicker (bẫy đã ghi ở `m02/features/inpatients/service.py`).

⚠️ CHÍNH VÌ SO CHUỖI mà `ngay` PHẢI được chuẩn hoá về 'YYYY-MM-DD' trước khi lọc —
xem `_ngay_iso`. Nguồn không trả sẵn dạng đó.
"""

from app.shared import gold

from ...common.pagination import paginate
from .repository import RevenueDailyRepository

SORTS = {
    "moi_nhat": lambda r: r["ngay"],            # đảo chiều bên dưới
    "cu_nhat": lambda r: r["ngay"],
    "cao_nhat": lambda r: float(r["doanh_thu"] or 0),
    "thap_nhat": lambda r: float(r["doanh_thu"] or 0),
}
_GIAM = {"moi_nhat", "cao_nhat"}


def _ngay_iso(v) -> str:
    """Ngày của nguồn → 'YYYY-MM-DD'. '20260429' và '2026-04-29' đều ra dạng sau.

    Đường silver khoá theo `date_key` kiểu SỐ YYYYMMDD (`fact_thu_ngan`), nên
    `CAST(date_key AS varchar)` cho '20260429' chứ KHÔNG phải ISO — dù contract
    (`schemas.RevenueDayRow.ngay`) ghi 'YYYY-MM-DD'. Trước khi có hàm này, filter
    khoảng ngày so thẳng '20260429' với '2026-04-29': ký tự thứ 5 là '0' (0x30) so
    với '-' (0x2D), nên MỌI dòng đều `>= tu_ngay` và KHÔNG dòng nào `<= den_ngay`
    → chọn khoảng ngày là bảng trắng, chọn mỗi "từ ngày" thì như không lọc. Bảng
    vẫn hiện đúng ngày vì `dayjs('20260429')` bên front-end đọc được cả hai dạng,
    nên lỗi chỉ lộ ra ở bộ lọc.

    Đặt ở service (không phải trong SQL) để chuẩn hoá cho CẢ HAI tầng nguồn: mart
    partner của tầng gold cũng khoá `date_key` và không có gì bảo đảm nó là DATE.
    """
    s = str(v)[:10]
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s


class RevenueDailyService:
    def __init__(self, repo: RevenueDailyRepository):
        self.repo = repo

    def revenue_daily(self, page, page_size, tu_ngay, den_ngay, sort) -> dict:
        tu = gold.safe_date(tu_ngay, "tu_ngay") if tu_ngay else None
        den = gold.safe_date(den_ngay, "den_ngay") if den_ngay else None

        ket_qua = self.repo.doanh_thu_theo_ngay()
        rows = [dict(r) for r in ket_qua["items"]]
        for r in rows:
            r["ngay"] = _ngay_iso(r["ngay"])
            r["doanh_thu"] = float(r["doanh_thu"] or 0)

        if tu:
            rows = [r for r in rows if r["ngay"] and r["ngay"] >= tu]
        if den:
            rows = [r for r in rows if r["ngay"] and r["ngay"] <= den]

        key = SORTS.get(sort, SORTS["moi_nhat"])
        rows.sort(key=key, reverse=sort in _GIAM or sort not in SORTS)

        tong = sum(r["doanh_thu"] for r in rows)
        ngay_co = sorted(r["ngay"] for r in rows if r["ngay"])

        return paginate(
            rows, page, page_size,
            tong_doanh_thu=tong,
            so_ngay=len(rows),
            tu_ngay=ngay_co[0] if ngay_co else None,
            den_ngay=ngay_co[-1] if ngay_co else None,
            # Trung bình trên SỐ NGÀY CÓ DỮ LIỆU, không phải số ngày của khoảng: kỳ
            # mart có ngày trống, chia cho khoảng lịch sẽ kéo trung bình xuống sai.
            trung_binh_ngay=round(tong / len(rows), 2) if rows else 0,
            nguon=ket_qua["nguon"],
        )
