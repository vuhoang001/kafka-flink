"""Truy vấn /surgeries — danh sách ca mổ (3 bộ lọc dùng chung 1 câu)."""

from ...common.repository import BasePhauThuatRepository

# Điều kiện WHERE của từng bộ lọc. `<> 0` chứ không `IS NOT NULL` — mã 0 = "Không"
# (bẫy #2 ở common/repository.py). Khai thành hằng để 3 danh sách không bao giờ
# lệch định nghĩa với 3 card KPI đếm cùng chuyện đó.
LOC_TAT_CA = "tat_ca"
LOC_TAI_BIEN = "tai_bien"
LOC_TU_VONG = "tu_vong"

_DIEU_KIEN = {
    LOC_TAT_CA: None,
    LOC_TAI_BIEN: "f.ma_tt_tai_bien <> 0",
    LOC_TU_VONG: "f.ma_tinh_trang_tv <> 0",
}

# Trạng thái CA MỔ — suy từ mốc kết thúc, KHÔNG từ `ma_trang_thai_phong_mo`
# (bẫy #4 ở common/repository.py). Mã trạng thái phòng là ảnh chụp lúc ghi ca và
# lệch khỏi sự thật khi điều dưỡng quên bấm kết thúc; cột `time_ket_thuc` thì không.
TT_DANG_MO = "dang_mo"
TT_DA_KET_THUC = "da_ket_thuc"

_DIEU_KIEN_TRANG_THAI = {
    TT_DANG_MO: "f.time_ket_thuc_phau_thuat IS NULL",
    TT_DA_KET_THUC: "f.time_ket_thuc_phau_thuat IS NOT NULL",
}


class SurgeryCasesRepository(BasePhauThuatRepository):
    def ca_mo(self, loc: str, limit: int,
              tu_ngay: str | None = None, den_ngay: str | None = None,
              trang_thai: str | None = None) -> list[dict] | None:
        """Ca mổ trong khoảng ngày, theo bộ lọc.

        KHOẢNG NGÀY mặc định = ngày báo cáo (spec: "hôm nay"). Truyền `tu_ngay` /
        `den_ngay` để phục vụ bộ lọc Thời gian mà spec yêu cầu cho 2 danh sách tai
        biến & tử vong — chúng thưa tới mức xem một ngày thường ra 0–1 dòng, phải
        nhìn được cả tuần/tháng mới thấy xu hướng.

        Ngày lọc theo mốc BẮT ĐẦU mổ, không phải kết thúc: ca đang mổ chưa có mốc
        kết thúc, lọc theo kết thúc là mất đúng những ca đang diễn ra.

        `trang_thai` lọc theo mốc KẾT THÚC (đang mổ = chưa đóng). Đây là bộ lọc
        riêng, độc lập với `loc` — xem ba ca tai biến nào còn đang mổ là câu hỏi
        hợp lệ, nên hai chiều lọc phải cộng được với nhau chứ không loại trừ nhau.

        `date` của Trino nhận chuỗi ISO qua literal DATE '...' — tham số đã được
        router validate bằng `datetime.date` nên tới đây luôn là YYYY-MM-DD, không
        có đường nào nhét chuỗi tự do vào câu SQL.
        """
        dieu_kien = [self._khoang_ngay(tu_ngay, den_ngay)]
        them = _DIEU_KIEN.get(loc)
        if them:
            dieu_kien.append(them)
        # Giá trị đã được router ép qua Enum nên chỉ có 2 khoá hợp lệ tới được đây.
        loc_tt = _DIEU_KIEN_TRANG_THAI.get(trang_thai) if trang_thai else None
        if loc_tt:
            dieu_kien.append(loc_tt)

        return self._q(
            f"SELECT f.ca_phau_thuat_id, "
            f"       CAST({self.ts('f.time_bat_dau_phau_thuat')} AS varchar) AS ngay_thuc_hien, "
            # NULL = ca chưa đóng; service suy `trang_thai` từ đúng cột này.
            f"       CAST({self.ts('f.time_ket_thuc_phau_thuat')} AS varchar) AS time_ket_thuc, "
            f"       f.benh_nhan_ma AS ma_benh_nhan, "
            f"       f.benh_nhan_ten AS ten_benh_nhan, "
            f"       f.ten_dich_vu, "
            f"       pm.ten_phong_mo, "
            f"       {self._COT_EKIP}, "
            # Mô tả từ dim, KHÔNG trả mã ra FE: "1" không nói lên điều gì, còn
            # "Tai biến do gây mê" thì là cột phân loại của bảng.
            f"       tb.mo_ta_tt_tai_bien AS mo_ta_tai_bien, "
            f"       tv.mo_ta_tinh_trang_tv AS mo_ta_tu_vong "
            f"FROM {self.t('fact_phau_thuat')} f "
            f"LEFT JOIN {self.t('dim_phong_mo')} pm ON pm.ma_phong_mo = f.ma_phong_mo "
            f"LEFT JOIN {self.t('dim_tai_bien')} tb ON tb.ma_tt_tai_bien = f.ma_tt_tai_bien "
            f"LEFT JOIN {self.t('dim_tu_vong')} tv ON tv.ma_tinh_trang_tv = f.ma_tinh_trang_tv "
            f"{self._join_ekip()}"
            f"WHERE {' AND '.join(dieu_kien)} "
            f"ORDER BY {self.ts('f.time_bat_dau_phau_thuat')} DESC "
            f"LIMIT {limit}", None)

    def _khoang_ngay(self, tu_ngay: str | None, den_ngay: str | None) -> str:
        """Fragment WHERE cho khoảng ngày. Không truyền gì → đúng ngày báo cáo."""
        ngay = f"date({self.ts('f.time_bat_dau_phau_thuat')})"
        if not tu_ngay and not den_ngay:
            return f"{ngay} = {self._ngay_neo()}"
        # Chỉ có một đầu thì đầu kia thả tự do — "từ 01/07" là khoảng mở hợp lệ.
        moc = []
        if tu_ngay:
            moc.append(f"{ngay} >= DATE '{tu_ngay}'")
        if den_ngay:
            moc.append(f"{ngay} <= DATE '{den_ngay}'")
        return " AND ".join(moc)
