"""Business logic /kpis — 4 thẻ thống kê của tab "Tổng quan nhân sự".

Bốn thẻ theo spec, mỗi thẻ một chỉ số chính + một sub chỉ số ở dòng `trend`:

  0. "Tổng nhân sự"          · trend = phân rã BS · ĐD · KTV
  1. "Đang nghỉ/phép"        · trend = % lực lượng
  2. "Thiếu ca trực"         · trend = số khoa đang thiếu + tên khoa
  3. "CCHN hết hạn 90 ngày"  · trend = nhắc gia hạn / số đã quá hạn

THỨ TỰ THẺ LÀ HỢP ĐỒNG với front-end (`hdos-v3` map theo vị trí trong mảng), nên
đổi thứ tự ở đây thì phải soát lại phía FE — cùng cái bẫy `dashboard/features/
kpis/service.py` và `m02/features/kpis/service.py` đã ghi.

KHÔNG CÓ MOCK. Đọc không được thì thẻ ghi "chưa đọc được kho dữ liệu" và value 0,
KHÔNG bịa số: trên giao diện số bịa trông y hệt số thật. Đây là quy ước chung với
m03/m04/m06/m10 — khác `dashboard`, nơi thẻ cố ý giữ mock vì dải KPI là thứ đầu
tiên người ta nhìn thấy và để trắng trông như hệ thống sập.

BA MỐC NEO TRÊN BỐN THẺ, và mỗi thẻ nói ra mốc của mình trong `trend`:
    thẻ 0        → không có mốc (sĩ số hiện tại của `dim_nhan_vien`)
    thẻ 1        → THÁNG KPI mới nhất
    thẻ 2        → NGÀY có lịch trực mới nhất
    thẻ 3        → HÔM NAY (hạn chứng chỉ so với current_date — xem bẫy #1)
Gộp thành một nhãn "hôm nay" ở đầu trang là hứa một điều không đúng.
"""

from app.shared.song_song import nap_truoc

from ...common.repository import NGUONG_CANH_BAO_NGAY, NHOM_BS, NHOM_DD, NHOM_KTV

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


def _nhan_thang(thang_key) -> str:
    """202606 → 'tháng 06/2026'. Nhãn kỳ cho thẻ neo theo tháng."""
    if not thang_key:
        return "chưa rõ kỳ"
    s = str(thang_key)
    return f"tháng {s[4:6]}/{s[:4]}"


def _nhan_ngay(ngay_key) -> str:
    """20260727 → '27/07'. Nhãn ngày cho thẻ neo theo lịch trực."""
    if not ngay_key:
        return "chưa rõ ngày"
    s = str(ngay_key)
    return f"{s[6:8]}/{s[4:6]}"


class KpisService:
    def __init__(self, repo):
        self.repo = repo

    def kpis(self) -> list[dict]:
        # 4 truy vấn độc lập, câu nào cũng chạy. Nạp trước song song để 4 hàm dưới
        # trúng cache. `tong_nhan_su` được hai card dùng chung — cache lo phần đó,
        # ở đây không cần kể tên nó hai lần.
        nap_truoc(
            self.repo.tong_nhan_su,
            self.repo.trang_thai_ky_moi,
            self.repo.thieu_ca_truc,
            self.repo.cchn_sap_het_han,
        )
        return [
            self._tong_nhan_su(),
            self._dang_nghi(),
            self._thieu_ca_truc(),
            self._cchn_het_han(),
        ]

    # ── Thẻ 0: Tổng nhân sự (spec: phân rã BS · ĐD · KTV) ────────────────────
    def _tong_nhan_su(self) -> dict:
        """Sĩ số toàn viện + phân rã ba nhóm chức danh.

        `value` LÀ TỔNG TOÀN BỘ nhân sự, còn `trend` chỉ kể tên ba nhóm y tế —
        nên BS + ĐD + KTV có thể NHỎ HƠN value (khối hỗ trợ: kế toán viện phí,
        giám định BHYT). Chênh đó là thật, không phải lỗi cộng; nhãn ghi rõ ba
        nhóm nào đang được kể để người đọc không đi cộng lại rồi tưởng sai.
        """
        rows = self.repo.tong_nhan_su()
        if rows is None:
            return {"label": "Tổng nhân sự", "value": 0, "trend": CHUA_DOC_DUOC,
                    "status": "info"}

        theo_nhom = {r["nhom"]: int(r["so_nguoi"] or 0) for r in rows}
        tong = sum(theo_nhom.values())
        bs, dd, ktv = (theo_nhom.get(k, 0) for k in (NHOM_BS, NHOM_DD, NHOM_KTV))
        khac = tong - bs - dd - ktv
        trend = f"BS:{bs} · ĐD:{dd} · KTV:{ktv}"
        if khac:
            trend += f" · khối hỗ trợ:{khac}"
        return {"label": "Tổng nhân sự", "value": tong, "trend": trend, "status": "info"}

    # ── Thẻ 1: Đang nghỉ/phép + % lực lượng ─────────────────────────────────
    def _dang_nghi(self) -> dict:
        """Số người VẮNG MẶT ở tháng KPI mới nhất, và tỷ lệ trên tổng lực lượng.

        MẪU SỐ LÀ SĨ SỐ `dim_nhan_vien`, không phải số người có dòng KPI trong
        tháng: người đang nghỉ dài có thể không được chấm KPI, nên lấy fact làm
        mẫu số là để phần đang nghỉ tự trừ khỏi chính mẫu số của nó — tỷ lệ luôn
        đẹp bất kể thực tế (xem `tong_nhan_su`).

        Spec ghi nhịp "Thời gian thực / Hằng ngày" nhưng `fact_kpi_van_hanh` chỉ
        có hạt THÁNG, nên đây là ẢNH CHỤP CUỐI THÁNG chứ không phải số hôm nay.
        Nhãn nói ra điều đó thay vì im lặng để người xem tưởng là realtime.
        """
        rows = self.repo.trang_thai_ky_moi()
        if rows is None:
            return {"label": "Đang nghỉ/phép", "value": 0, "trend": CHUA_DOC_DUOC,
                    "status": "info"}

        vang = sum(int(r["so_nguoi"] or 0) for r in rows if r.get("la_vang_mat"))
        thang = _nhan_thang(rows[0].get("thang_key") if rows else None)

        si_so_rows = self.repo.tong_nhan_su() or []
        si_so = sum(int(r["so_nguoi"] or 0) for r in si_so_rows)
        if si_so:
            pct = vang / si_so * 100
            trend = f"{pct:.1f}% lực lượng · {thang}"
        else:
            trend = f"chưa có sĩ số để tính tỷ lệ · {thang}"
        # Ngưỡng cảnh báo: >10% lực lượng vắng mặt là mức phải điều phối lại.
        status = "warning" if si_so and vang / si_so > 0.10 else "info"
        return {"label": "Đang nghỉ/phép", "value": vang, "trend": trend, "status": status}

    # ── Thẻ 2: Thiếu ca trực ────────────────────────────────────────────────
    def _thieu_ca_truc(self) -> dict:
        """Số LƯỢT CA (khoa × ca) còn thiếu người trong ngày có lịch mới nhất.

        ⚠️ SPEC ĐỌC ĐƯỢC HAI KIỂU và đây là chỗ phải chọn: phần mô tả ghi "số vị
        trí/ca trực còn thiếu người", dòng con lại ghi "Số Khoa đang thiếu người
        trực". Chọn ĐẾM LƯỢT CA vì công thức spec viết rõ hơn cả hai — "đếm số
        khoa/ca chưa đủ người" — và vì đó là đơn vị hành động: điều phối là xếp
        người vào một CA cụ thể, không phải vào một khoa. Số khoa vẫn có, nằm ở
        `trend`, nên không mất thông tin của cách đọc kia.

        Bảng /shift-gaps mở ra từ thẻ này đọc CÙNG truy vấn, nên tổng của bảng
        luôn bằng số trên thẻ.
        """
        rows = self.repo.thieu_ca_truc()
        if rows is None:
            return {"label": "Thiếu ca trực", "value": 0, "trend": CHUA_DOC_DUOC,
                    "status": "info"}
        if not rows:
            return {"label": "Thiếu ca trực", "value": 0,
                    "trend": "đủ người mọi ca", "status": "success"}

        khoa = sorted({r["ten_phong_ban"] for r in rows if r.get("ten_phong_ban")})
        ngay = _nhan_ngay(rows[0].get("ngay_key"))
        ten = ", ".join(khoa[:3]) + ("…" if len(khoa) > 3 else "")
        return {
            "label": "Thiếu ca trực",
            "value": len(rows),
            "trend": f"{len(khoa)} khoa ({ten}) · {ngay}",
            "status": "critical" if len(rows) > 5 else "warning",
        }

    # ── Thẻ 3: CCHN hết hạn trong 90 ngày ───────────────────────────────────
    def _cchn_het_han(self) -> dict:
        """Số NGƯỜI có chứng chỉ hành nghề hết hạn trong 90 ngày tới.

        ĐẾM NGƯỜI, KHÔNG ĐẾM TỜ, và CHỈ loại CCHN — xem bẫy #2 và #6 ở
        `common/repository.py`. Vì thế số này NHỎ HƠN số dòng của tab
        Credentialing (tab đó liệt kê mọi loại chứng chỉ, mỗi tờ một dòng). Hai
        con số khác nhau một cách có chủ ý.

        `qua_han` KHÔNG cộng vào `value`: đã quá hạn là tình trạng KHÁC và tệ hơn
        "sắp hết hạn" — người đó đang hành nghề không có giấy phép hợp lệ. Gộp
        vào một con số là giấu mất nhóm khẩn cấp bên trong nhóm cần nhắc nhở.
        """
        row = self.repo.cchn_sap_het_han()
        label = f"CCHN hết hạn {NGUONG_CANH_BAO_NGAY} ngày"
        if row is None:
            return {"label": label, "value": 0, "trend": CHUA_DOC_DUOC, "status": "info"}

        sap = int(row.get("sap_het_han") or 0)
        qua = int(row.get("qua_han") or 0)
        if qua:
            return {"label": label, "value": sap,
                    "trend": f"⚠ {qua} người ĐÃ quá hạn", "status": "critical"}
        return {"label": label, "value": sap,
                "trend": "nhắc gia hạn" if sap else "không có ai sắp hết hạn",
                "status": "warning" if sap else "success"}
