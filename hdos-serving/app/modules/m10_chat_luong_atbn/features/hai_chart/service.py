"""Business logic /hai — biểu đồ Kiểm soát nhiễm khuẩn (KSNK).

BIỂU ĐỒ VẼ TỶ LỆ ĐỐI CHIẾU NGƯỠNG, KHÔNG VẼ ĐIỂM ĐÁNH GIÁ — và đây là chỗ spec
nói không rõ: cột "Điểm đánh giá thực tế" trong bảng thiết kế trỏ vào
`fact_giam_sat_nhiem_khuan` mà không nói cột nào, trong khi hàng dưới lại đòi so
với "Ngưỡng khuyến cáo" của `dim_chi_tieu_ksnk`. Hai cột ứng viên không so được
với nhau: `diem_danh_gia` là thang 1–5, còn ngưỡng WHO là 1.5 ca/1000 ngày-thiết
bị. Vẽ điểm 3.5 cạnh đường ngưỡng 1.5 thì mọi chỉ tiêu đều "vượt ngưỡng" một cách
vô nghĩa. Nên trục chính là `ty_le`, và `diem` vẫn được trả kèm để giao diện hiện
ở tooltip / cột phụ nếu muốn.

TỶ LỆ LUÔN TÍNH LẠI TỪ TỬ/MẪU, không lấy cột `ty_le` bên gửi: đó là số phi cộng,
mà mỗi dòng ở đây đã gộp nhiều khoa.
"""

from app.shared import gold
from app.shared.song_song import nap_truoc

from ...common.repository import DIEM_TOI_DA_KSNK, KY_THANG
from .repository import HaiChartRepository

CHUA_DOC_DUOC = "chưa đọc được kho dữ liệu"


class HaiChartService:
    def __init__(self, repo: HaiChartRepository):
        self.repo = repo

    def hai(self, ma_ky=None) -> dict:
        ky = self._ky(ma_ky)
        # Hai truy vấn độc lập, cả hai đều chạy. `ten_ky(ky)` chỉ được gọi khi có
        # `ky` nên chỉ nạp trước trong đúng trường hợp đó — nạp vô điều kiện là
        # thêm một câu SQL cho lượt xem kỳ mặc định, tức là làm chậm ca phổ biến
        # nhất để tiết kiệm cho ca hiếm.
        truoc = [lambda: self.repo.theo_chi_tieu(ky),
                 lambda: self.repo.ky_hien_hanh("fact_giam_sat_nhiem_khuan", KY_THANG)]
        if ky:
            truoc.append(lambda: self.repo.ten_ky(ky))
        nap_truoc(*truoc)

        rows = self.repo.theo_chi_tieu(ky)
        hien = self.repo.ky_hien_hanh("fact_giam_sat_nhiem_khuan", KY_THANG)
        if rows is None:
            return {"items": [], "ma_ky": ky or (hien or {}).get("ma_ky"),
                    "ky_label": CHUA_DOC_DUOC}
        # Biểu đồ gộp theo CHỈ TIÊU nên câu query không mang cột kỳ về — nhãn phải
        # tra riêng. Không lấy tạm `ma_ky` làm nhãn: khoá kỹ thuật ("2026-M07")
        # không phải thứ để người dùng đọc, và màn hình bên cạnh gọi cùng kỳ đó là
        # "Tháng 7/2026".
        return {
            "items": [self._row(r) for r in rows],
            "ma_ky": ky or (hien or {}).get("ma_ky"),
            "ky_label": self.repo.ten_ky(ky) if ky else (hien or {}).get("ten_ky"),
            "diem_toi_da": DIEM_TOI_DA_KSNK,
        }

    def _ky(self, ma_ky) -> str | None:
        if not ma_ky:
            return None
        an_toan = gold.safe_str(ma_ky)
        return an_toan if self.repo.ky_hop_le(an_toan) else None

    @staticmethod
    def _row(r: dict) -> dict:
        mau = r.get("mau_so") or 0
        he_so = r.get("he_so_quy_doi") or 1
        # Chưa nộp số trong kỳ ⇒ mẫu số 0 ⇒ tỷ lệ None (KHÔNG phải 0). Trả 0 là
        # nói "không có ca nhiễm khuẩn nào", tức là bịa một kết quả rất tốt.
        ty_le = round(r["tu_so"] / mau * he_so, 3) if mau else None
        nguong = r.get("nguong")
        dat = None
        if ty_le is not None and nguong is not None:
            # CHIỀU TỐT quyết định dấu phép so — vệ sinh tay càng cao càng tốt.
            dat = ty_le <= nguong if r.get("chieu_tot") != "CAO_TOT" else ty_le >= nguong
        diem = r.get("diem")
        return {
            "ma_chi_tieu": r["ma_chi_tieu"],
            "ten_chi_tieu": r.get("ten_chi_tieu"),
            "nhom_chi_tieu": r.get("nhom_chi_tieu"),
            "ten_tu_so": r.get("ten_tu_so"),
            "ten_mau_so": r.get("ten_mau_so"),
            "tu_so": r.get("tu_so") or 0,
            "mau_so": mau,
            "he_so_quy_doi": r.get("he_so_quy_doi"),
            "ty_le": ty_le,
            "nguong": float(nguong) if nguong is not None else None,
            "chieu_tot": r.get("chieu_tot"),
            "dat_nguong": dat,
            "don_vi_tinh": r.get("don_vi_tinh"),
            "diem": round(float(diem), 2) if diem is not None else None,
            "diem_toi_da": DIEM_TOI_DA_KSNK,
            "so_khoa": r.get("so_khoa") or 0,
        }
