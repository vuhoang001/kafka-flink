"""Business logic /staff — bảng "Giám sát Tuân thủ & Hoạt động Nhân sự Lâm sàng".

Bảy cột theo spec: Nhân viên (tên + mã) · Chức danh · Khoa · KPI tháng (%) ·
CME (giờ/định mức) · CCHN (ngày hết hạn) · Trạng thái.

HỢP ĐỒNG WIRE GIỮ NGUYÊN BẢN CŨ, đây là ràng buộc chứ không phải lựa chọn:
`hdos-v3/src/features/hr/schemas/hr.schema.ts` đã khai `staffResponseSchema` với
7 khoá `name · title · dept · kpi · cert_expiry · status · cme_hours`, và cả bảy
đều BẮT BUỘC, không nhận null. Đổi tên khoá ở đây là làm vỡ Zod và sập trang M09
— cùng cái đã xảy ra với M04/M06 khi backend đổi hợp đồng một mình.

HỆ QUẢ PHẢI CHẤP NHẬN, và phải nói ra: `kpi` / `cme_hours` là `z.number()` nên
KHÔNG gửi được null. Người chưa được chấm KPI kỳ này vì thế nhận 0 — mà 0 với
"chưa chấm" là hai chuyện khác hẳn. Không nuốt luôn khác biệt đó: mỗi dòng kèm
`co_kpi` / `co_cme` (bool) và `kpi_muc_tieu` / `cme_dinh_muc`, để bảng phân biệt
được "0%" với "—". FE nên chuyển sang đọc mấy trường đó; Zod bỏ qua khoá lạ nên
thêm vào không làm vỡ gì.

`cert_expiry` là `z.string().min(1)` nên cũng không gửi rỗng được — người chưa
khai CCHN nhận "—", KHÔNG nhận "" (chuỗi rỗng làm vỡ Zod) và KHÔNG nhận một ngày
bịa.
"""

from app.shared import gold

from ...common.status import (
    ma_trang_thai_fe,
    phan_tram_cme,
    tone_cme,
    trang_thai_chung_chi,
)

KHONG_CO = "—"


class StaffService:
    def __init__(self, repo):
        self.repo = repo

    def staff(self, dept=None, status=None) -> list[dict]:
        """Mọi giá trị từ query string đi qua `gold.safe_str` TRƯỚC khi vào SQL.

        `trino_client.query()` nhận SQL THÔ (driver không hỗ trợ bind param qua
        helper này), nên đây là hàng rào duy nhất — cùng quy ước m01 đang dùng
        cho `q` / `ngay`. Đừng f-string thẳng input của người dùng vào repository.
        """
        rows = self.repo.staff(
            gold.safe_str(dept) if dept else None,
            gold.safe_str(status) if status else None,
        )
        if rows is None:
            return []
        return [self._dong(r) for r in rows]

    def _dong(self, r: dict) -> dict:
        kpi = r.get("kpi_phan_tram")
        muc_tieu = r.get("kpi_muc_tieu")
        gio_cme = r.get("so_gio_cme")
        dinh_muc = r.get("dinh_muc_cme")
        pct_cme = phan_tram_cme(gio_cme, dinh_muc)

        con_lai = r.get("cchn_con_lai")
        het_han = r.get("cchn_ngay_het_han")
        cchn_nhan, cchn_tone = trang_thai_chung_chi(
            con_lai, r.get("cchn_con_hieu_luc") is not False)

        return {
            # ── 7 khoá của hợp đồng FE (không đổi tên, không gửi null) ──
            "name": r.get("ten_nhan_vien") or r.get("ma_nhan_vien") or KHONG_CO,
            "title": r.get("vai_tro") or KHONG_CO,
            "dept": r.get("ten_phong_ban") or KHONG_CO,
            "kpi": round(float(kpi), 1) if kpi is not None else 0,
            # Spec ghi "định dạng YYYY-MM" — cắt 7 ký tự đầu của ISO date.
            "cert_expiry": str(het_han)[:7] if het_han else KHONG_CO,
            "status": ma_trang_thai_fe(r.get("ma_trang_thai"), r.get("la_vang_mat")),
            "cme_hours": int(gio_cme) if gio_cme is not None else 0,

            # ── Trường THÊM: phần hợp đồng cũ không diễn đạt được ──
            "ma_nhan_vien": r.get("ma_nhan_vien"),
            "ma_phong_ban": r.get("ma_phong_ban"),
            # Phân biệt "0%" với "chưa chấm kỳ này" — xem docstring module.
            "co_kpi": kpi is not None,
            "co_cme": gio_cme is not None,
            # Mục tiêu KPI là CỘT, không phải hằng 100: khối hỗ trợ có mục tiêu 95.
            "kpi_muc_tieu": round(float(muc_tieu), 1) if muc_tieu is not None else None,
            "kpi_dat_muc_tieu": (None if kpi is None or not muc_tieu
                                 else float(kpi) >= float(muc_tieu)),
            "thang_kpi": r.get("thang_kpi"),
            # Định mức CME đọc từ dữ liệu, không hardcode 60 (spec tự mâu thuẫn —
            # xem `common/status.py: phan_tram_cme`).
            "cme_dinh_muc": int(dinh_muc) if dinh_muc is not None else None,
            "cme_phan_tram": pct_cme,
            "cme_tone": tone_cme(pct_cme),
            # Trạng thái THẬT của dim (10 giá trị), bên cạnh mã ON/OFF/LEAVE đã gộp.
            "trang_thai_label": r.get("ten_trang_thai"),
            "cchn_ngay_het_han": str(het_han) if het_han else None,
            "cchn_so_ngay_con_lai": int(con_lai) if con_lai is not None else None,
            "cchn_trang_thai": cchn_nhan,
            "cchn_tone": cchn_tone,
        }
