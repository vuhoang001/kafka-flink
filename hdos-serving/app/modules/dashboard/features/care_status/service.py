"""Business logic /care-status — xoay 1 dòng × 7 cột của repo thành 7 dòng widget.

Repo trả một dòng rộng (dang_ky, cho_kham, …) vì đó là hình dạng rẻ nhất để đếm
trong một lượt truy vấn; widget lại cần một danh sách có thứ tự kèm nhãn và ý nghĩa.
Chỗ xoay đó nằm ở đây, không nằm trong SQL: nhãn tiếng Việt và "Ý nghĩa" là chuyện
trình bày, đẩy vào SQL thì mỗi lần sửa câu chữ lại phải sửa truy vấn.

Silver chưa nạp / Trino chưa trả lời → rơi về `data.PATIENT_FLOW` (mock cũ của
dashboard) để màn demo không trắng, và số nào mock không có thì để 0. Mỗi dòng
mang `nguon` (silver · mock) để chỗ rơi đó không im lặng — xem `common/schemas.py`.
"""

from app.shared import gold

from ... import data
from ...common.care_status import TRANG_THAI
from ...common.schemas import NGUON_MOCK, NGUON_SILVER
from .repository import CareStatusRepository

# Nhãn mock cũ → khoá mới. `data.PATIENT_FLOW` là 6 chặng của endpoint
# /patient-flow đời đầu; nó không có "Kê đơn"/"Hoàn thành" và có "Thanh toán"
# (nay là "Hoàn thành"), nên đây là ánh xạ gần nhất, không phải 1–1.
_MOCK_THEO_MA = {
    "dang_ky": "Đăng ký",
    "cho_kham": "Chờ khám",
    "dang_kham": "Đang khám",
    "cho_cls": "Chờ CLS",
    "nhan_kq": "Nhận KQ",
    "hoan_thanh": "Thanh toán",
}


class CareStatusService:
    def __init__(self, repo: CareStatusRepository):
        self.repo = repo

    def care_status(self, ngay: str | None = None) -> list[dict]:
        dem = self.repo.care_status(gold.safe_date(ngay, "ngay"))
        nguon = NGUON_SILVER
        if dem is None:
            nguon = NGUON_MOCK
            mock = {c["stage"]: c["count"] for c in data.PATIENT_FLOW}
            dem = {ma: mock.get(_MOCK_THEO_MA.get(ma, ""), 0)
                   for ma, _, _ in TRANG_THAI}

        return [
            {"ma": ma, "ten": ten, "mo_ta": mo_ta,
             "so_luong": int(dem.get(ma) or 0), "thu_tu": i, "nguon": nguon}
            for i, (ma, ten, mo_ta) in enumerate(TRANG_THAI, start=1)
        ]
