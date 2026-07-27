"""Business logic /inpatients — danh sách BN nội trú từ silver.

Lọc theo khoa / trạng thái / cờ nguy kịch làm ngay trên danh sách repo trả về
(Python, giống `bor_by_department`) — data nhỏ nên rẻ và tránh nối chuỗi SQL từ
input người dùng. Lọc theo TÊN bệnh nhân vẫn để front-end làm (tức thì).
"""

from .repository import InpatientsRepository


class InpatientsService:
    def __init__(self, repo: InpatientsRepository):
        self.repo = repo

    def inpatients(
        self,
        khoa: str | None = None,
        trang_thai: str | None = None,
        nguy_kich: bool | None = None,
        tu_ngay: str | None = None,
        den_ngay: str | None = None,
    ) -> list[dict]:
        rows = self.repo.inpatients_silver()

        if khoa:
            # Khớp ĐÚNG (không phân biệt hoa/thường). Trước đây khớp MỘT PHẦN, nhưng
            # người gọi duy nhất là dropdown "Khoa" của FE — nó luôn gửi TÊN ĐẦY ĐỦ
            # lấy từ chính `dim_phong_ban`. Khớp một phần ở đó chỉ tạo bẫy: chọn
            # "Nội tổng hợp" sẽ kéo theo cả "Nội tổng hợp 2" nếu HIS có khoa đó,
            # và người dùng không có cách nào thu hẹp lại.
            want = khoa.strip().lower()
            rows = [r for r in rows if (r["ten_phong_ban"] or "").strip().lower() == want]

        if trang_thai:
            # Khớp ĐÚNG (không phân biệt hoa/thường) vì đây là danh mục đóng.
            want = trang_thai.strip().lower()
            rows = [r for r in rows if (r["ten_trang_thai_dt"] or "").lower() == want]

        if nguy_kich is not None:
            rows = [r for r in rows if bool(r["is_nguy_kich"]) == nguy_kich]

        # Khoảng NGÀY NHẬP VIỆN. `time_nhap_vien_dt` là ISO-8601, cắt 10 ký tự đầu
        # ra 'YYYY-MM-DD' — so sánh chuỗi ISO đúng bằng so sánh ngày. den_ngay tính
        # CẢ ngày đó (>= tu_ngay và <= den_ngay).
        #
        # Dòng THIẾU ngày nhập viện bị loại khi có bất kỳ mốc nào — trước đây `""`
        # bị chặn bởi `>= tu_ngay` nhưng lại lọt qua `<= den_ngay`, nên cùng một
        # dòng lúc ẩn lúc hiện tuỳ người dùng kéo đầu nào của RangePicker.
        if tu_ngay:
            lo = tu_ngay.strip()[:10]
            rows = [r for r in rows if (r["time_nhap_vien_dt"] or "")[:10] >= lo]
        if den_ngay:
            hi = den_ngay.strip()[:10]
            rows = [r for r in rows
                    if r["time_nhap_vien_dt"] and r["time_nhap_vien_dt"][:10] <= hi]

        return rows
