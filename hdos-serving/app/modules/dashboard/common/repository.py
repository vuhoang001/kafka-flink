"""Base repository dùng chung cho mọi nghiệp vụ Executive Dashboard.

Giữ `db` (nguồn thực thi) + 2 nguồn dữ liệu + các FRAGMENT SQL lặp lại (mốc hôm
nay / hôm qua, ngày đăng ký khám) và các truy vấn nền mà NHIỀU nghiệp vụ đều cần
(công suất giường theo khoa, doanh thu). Repository của từng nghiệp vụ kế thừa
class này rồi chỉ thêm câu query riêng của nó.

`bed_occupancy()` và nhóm truy vấn DOANH THU đặt ở đây, KHÔNG đặt trong slice, vì
mỗi cái được DÙNG BỞI HAI WIDGET ĐỨNG CẠNH NHAU trên cùng một màn hình:

  • card "BOR toàn viện"  ↔ biểu đồ "Công suất giường theo khoa"
  • card "Doanh thu"      ↔ biểu đồ "Phân loại doanh thu"

Hai widget cạnh nhau phải cộng ra cùng một con số. Viết hai câu SQL riêng là cách
nhanh nhất để tile nói 78% còn biểu đồ cộng ra 74% — đúng cái bẫy
`m02/common/repository.py` đã ghi lại.

MỐC THỜI GIAN — vì sao `current_date` chứ không phải `max(date(...))`:
màn này nhãn nào cũng nói "HÔM NAY" (lượt khám hôm nay, doanh thu hôm nay). Lấy
ngày mới nhất CÓ dữ liệu thì hôm nào ingest chưa chạy, dashboard vẫn hiện số hôm
qua như thể vừa cập nhật và không ai biết. Chưa nạp thì widget ra 0 — đó là tín
hiệu ingest chưa chạy, không phải lỗi hiển thị. Cùng lập luận với
`_ngay_bao_cao_silver` của m01.

`current_date` / `current_timestamp` theo timezone SESSION, mà session luôn
Asia/Ho_Chi_Minh (`TRINO_TIMEZONE` trong `app/shared/trino_client.py`) — khớp giờ
VN lưu trong các cột `time_*`. Chạy session UTC thì từ 00:00–07:00 giờ VN sẽ lọc
nhầm sang ngày hôm trước.
"""

import os
from typing import Any

from app.core.database import Database
from app.core.sources import ExecutiveSources
from app.shared import gold

# Khoa NỘI TRÚ = khoa có kê giường. Khoa ngoại trú (so_giuong = 0) phải loại khỏi
# mọi phép tính BOR: chia cho 0 giường thì tỷ lệ vô nghĩa, mà để lẫn vào tổng toàn
# viện thì mẫu số phình lên và BOR toàn viện tụt xuống một cách giả tạo.
WARD = "p.so_giuong > 0"

# Điều kiện DOANH THU của `fact_thu_ngan` — phải GIỐNG HỆT M06
# (`m06/common/repository.py: DOANH_THU_SQL`), nếu không tile trên dashboard và
# card cùng tên ở màn Tài chính sẽ nói hai con số mà không ai hiểu tại sao.
#
# ⚠️ KIỂU BOOLEAN, viết `f.la_doanh_thu` chứ KHÔNG `= 1`: Trino không so boolean
# với số nguyên và cả câu hỏng: `query_or` nuốt lỗi rồi lặng lẽ rơi về mart.
DOANH_THU = "f.la_doanh_thu"

# ── TẦNG GOLD LÀM DỰ PHÒNG — TẮT MẶC ĐỊNH (04/08/2026) ───────────────────────
# Ba truy vấn doanh thu vẫn viết theo hai tầng (silver → gold), nhưng tầng gold
# CHỈ CHẠY khi bật cờ này. Mặc định tắt.
#
# Vì sao đổi mặc định: dự phòng im lặng làm người xem KHÔNG PHÂN BIỆT ĐƯỢC "hôm
# nay chưa có dữ liệu" với "hôm nay có dữ liệu". Xoá sạch silver ngày 04/08/2026
# rồi mở dashboard vẫn thấy card Doanh thu 66.015 triệu và biểu đồ phân loại 41 tỷ
# BHYT — số của mart partner, kỳ 17/01–12/06, đứng cạnh "Lượt khám hôm nay 0" và
# "BOR 0%". Nhãn `nguon: "gold"` có ghi kỳ dữ liệu, nhưng nhãn không cứu được ấn
# tượng đầu tiên: người dùng đọc con số trước, và kết luận việc xoá đã không chạy.
#
# Cùng lập luận M06 đã dùng khi bỏ hẳn tầng gold (`TaiChinhSources`): hai nguồn
# khác kỳ, khác hợp đồng cột, không được trộn trên một màn hình. Khác M06 ở chỗ
# đây giữ đường quay lại bằng ENV thay vì xoá code, vì tile tổng quan là nơi duy
# nhất từng có lý do chính đáng để hiện số cũ (môi trường chưa nối luồng ingest).
#
#     HDOS_DASHBOARD_GOLD_FALLBACK=1   → bật lại hành vi cũ
#
# Tắt thì widget ra 0 / rỗng — ĐÓ LÀ TÍN HIỆU ingest chưa chạy, đúng như đoạn
# "MỐC THỜI GIAN" ở đầu file đã chọn cho `current_date`.
GOLD_FALLBACK = os.environ.get("HDOS_DASHBOARD_GOLD_FALLBACK", "0") == "1"

# Bảng nào CÓ THẬT trong schema — cache theo TIẾN TRÌNH, khoá (schema, bảng).
#
# Vì sao cần: ba truy vấn doanh thu tầng silver trỏ vào `fact_thu_ngan` /
# `fact_ke_hoach_doanh_thu` — hai bảng CHƯA TỒN TẠI. Không có cache thì mỗi lần mở
# dashboard là 3 câu SQL chắc chắn lỗi, `query_or` nuốt lỗi nên người dùng không
# thấy gì, nhưng log Trino đầy dòng "Table does not exist" và CHE MẤT LỖI THẬT —
# đúng cái bẫy đã ghi khi bỏ card "Tổng bệnh nhân" trỏ vào bronze đã gỡ.
#
# Cache theo tiến trình, KHÔNG có TTL: ngày bảng được nạp thì restart container là
# nhận (deploy nào cũng restart). Đánh đổi có chủ ý — đơn giản hơn TTL và không có
# cửa sổ "bảng đã có mà vẫn coi như chưa".
_CO_BANG: dict[tuple[str, str], bool] = {}


class BaseExecutiveRepository:
    def __init__(self, db: Database, sources: ExecutiveSources):
        self.db = db
        self.silver = sources.silver
        self.gold = sources.gold

    def _q(self, sql: str, fallback: Any):
        return self.db.query_or(sql, fallback)

    # ── Fragment SQL ─────────────────────────────────────────────────────────
    def _ngay(self, col: str) -> str:
        """Ngày (DATE) của một cột `time_*` trên silver."""
        return f"date({self.silver.ts(col)})"

    @staticmethod
    def _date_key(moc: str) -> str:
        """Biểu thức DATE → khoá ngày YYYYMMDD kiểu int, để so với `date_key`.

        Hai fact tài chính khoá theo NGÀY dạng số chứ không có cột timestamp, nên
        không dùng được `date(...)` như các fact khác của dashboard. Ép sang int
        (không so chuỗi) để phép so không phụ thuộc collation.
        """
        return f"CAST(format_datetime({moc}, 'yyyyMMdd') AS integer)"

    def _cot_bh_tu(self) -> str:
        """Biểu thức tổng `bh_tu_tra`, hoặc NULL khi bảng chưa có cột đó.

        NULL chứ không phải 0 — 0 đồng bảo hiểm tư nhân là một khẳng định, "nguồn
        không tách được khoản này" là chuyện khác, và front-end hiện '—' cho NULL.
        """
        if gold.co_cot(self.db, self.silver, "fact_thu_ngan", "bh_tu_tra"):
            return "sum(coalesce(f.bh_tu_tra, 0))"
        return "CAST(NULL AS double)"

    def _co_bang(self, source, name: str) -> bool:
        """Bảng có tồn tại trong schema không (hỏi 1 lần rồi cache — xem `_CO_BANG`).

        Dùng để KHÔNG gửi truy vấn vào bảng chưa được nạp, thay vì gửi rồi để
        `query_or` nuốt lỗi. Hỏi `information_schema` chứ không `SHOW TABLES` vì câu
        này lọc được ngay bằng WHERE và chỉ trả 0/1 dòng.
        """
        key = (source.schema, name)
        if key not in _CO_BANG:
            cat, _, sch = source.schema.partition(".")
            rows = self._q(
                f"SELECT 1 FROM {cat}.information_schema.tables "
                f"WHERE table_schema = '{sch}' AND table_name = '{name}' LIMIT 1", None)
            _CO_BANG[key] = bool(rows)
        return _CO_BANG[key]

    @property
    def _cung_thoi_diem_hom_qua(self) -> str:
        """Điều kiện "hôm qua, TÍNH ĐẾN ĐÚNG GIỜ NÀY".

        Spec đòi so lượt khám hôm nay với **cùng thời điểm** hôm qua, không phải
        với cả ngày hôm qua. So với trọn ngày hôm qua thì sáng nào tỷ lệ cũng âm
        60–70% chỉ vì hôm nay mới chạy được vài giờ — một con số luôn đỏ và không
        nói lên điều gì.
        """
        ts = self.silver.ts("time_dang_ky_kham")
        return (
            f"{self._ngay('time_dang_ky_kham')} = current_date - INTERVAL '1' DAY "
            f"AND {ts} <= current_timestamp - INTERVAL '1' DAY"
        )

    # ── Truy vấn nền (nhiều nghiệp vụ dùng) ──────────────────────────────────
    def bed_occupancy(self) -> list[dict]:
        """Công suất giường theo khoa nội trú — nguồn của CẢ card BOR và biểu đồ.

        beds     = `dim_phong_ban.so_giuong` — số giường KẾ HOẠCH khai báo (spec 11).
        occupied = số GIƯỜNG đang có bệnh nhân tại khoa đó (spec 12), đếm bằng số
                   giường (distinct) còn một sự kiện giường ĐANG MỞ.

        ⚠️ ĐẾM GIƯỜNG, KHÔNG ĐẾM BỆNH NHÂN — đây là chỗ đã từng sai.
        Bản đầu đếm `count(DISTINCT fact_dieu_tri.luot_dieu_tri_id)` với
        `time_ra_vien IS NULL`, tức đếm ĐỢT ĐIỀU TRỊ (bệnh nhân). Hai cách ra số
        khác nhau và lệch có hệ thống, đo trên .60 ngày 30/07/2026:

            Khoa            KH   đếm giường   đếm đợt
            Cấp cứu          6       5           5
            Nhi khoa         8       7           8
            Nội tổng hợp    14       8           9
            Sản khoa        10       8           9
            Tim mạch         6       3           3
            Ung bướu         6       3           4
            ────────────────────────────────────────
            TỔNG            50      34 (68%)    38 (76%)

        Chênh 4 giường = 4 đợt điều trị ĐANG MỞ mà KHÔNG có sự kiện giường nào mở
        (bệnh nhân đã nhập viện nhưng chưa được gán giường, hoặc đang giữa hai
        giường khi chuyển khoa). Họ là bệnh nhân nội trú thật, nhưng KHÔNG chiếm
        giường nào — nên tính vào công suất giường là sai.

        Hệ quả nhìn thấy được: tile "BOR toàn viện" trên dashboard hiện 76% trong
        khi cùng tile đó ở màn M02 hiện 68%. Spec dòng 7/11/12 đều ghi "Dùng logic
        lấy dữ liệu như màn M02", và M02 (`m02/features/kpis/repository.py:
        hospital_bor`) đếm giường trên `fact_giuong_thay_doi` — nên đây mới là cách
        đúng. Cột "Danh sách Bảng HDOS" của spec ghi `fact_dieu_tri` là chỗ spec tự
        mâu thuẫn: bảng đó không đếm được giường.

        `fact_dieu_tri` VẪN dùng, nhưng cho đúng việc của nó: card "BN nội trú"
        (spec 5–6) đếm BỆNH NHÂN. Vì thế card đó (38) lớn hơn tổng giường đang dùng
        của biểu đồ (34) — hai con số khác nhau một cách có chủ ý, không phải lệch.

        KHÔNG lọc `loai_su_kien_giuong_id = 1`: ca chuyển giường thì sự kiện đang mở
        của họ là loại 2 (Đổi giường), lọc = 1 sẽ bỏ sót đúng các giường đó. Sự kiện
        Giải phóng (loại 3) luôn có `time_ket_thuc_nam` nên không lẫn vào đây. Chép
        nguyên cảnh báo này từ `m02/features/kpis/repository.py` — hai chỗ phải giống
        nhau, lệch một điều kiện là hai màn lại nói hai số.

        DIM đứng bên TRÁI (`dim_phong_ban LEFT JOIN fact_giuong_thay_doi`) nên khoa
        không có bệnh nhân nào vẫn ra dòng occupied = 0 — biểu đồ giữ nguyên số cột
        thay vì mất cột khi khoa đó trống. Điều kiện `time_ket_thuc_nam IS NULL` nằm
        trong ĐIỀU KIỆN JOIN chứ không phải WHERE: đặt ở WHERE thì LEFT JOIN thoái
        hoá thành INNER JOIN và mất đúng các khoa trống vừa nói.
        """
        return self._q(
            f"SELECT p.ten_phong_ban AS name, "
            f"       CAST(p.so_giuong AS integer) AS beds, "
            f"       CAST(count(DISTINCT g.ma_giuong_benh) AS integer) AS occupied "
            f"FROM {self.silver.table('dim_phong_ban')} p "
            f"LEFT JOIN {self.silver.table('fact_giuong_thay_doi')} g "
            f"       ON g.ma_phong_ban = p.ma_phong_ban "
            f"      AND g.time_ket_thuc_nam IS NULL "
            f"WHERE {WARD} "
            f"GROUP BY p.ten_phong_ban, p.so_giuong "
            # Sắp theo TỶ LỆ LẤP ĐẦY giảm dần (khoa nóng nhất lên đầu), không theo số
            # giường tuyệt đối: phải khớp ORDER BY của `/api/v1/m02/departments` để hai
            # biểu đồ cùng tên xếp khoa cùng thứ tự, người xem so hai màn không bị lệch
            # dòng. 100.0 * chứ không phải 1.0 *: nhân trước cho ra decimal scale rộng
            # để 0.75 và 0.833 không cùng làm tròn về 0.8 rồi hoà, đảo thứ tự khoa.
            f"ORDER BY 100.0 * count(DISTINCT g.ma_giuong_benh) / p.so_giuong DESC", [])

    # ══ DOANH THU ═══════════════════════════════════════════════════════════
    # Dùng chung cho CẢ card KPI "Doanh thu" và biểu đồ "Phân loại doanh thu": tổng
    # của biểu đồ phải bằng số trên card, nên hai widget không được có hai câu SQL
    # riêng. Cùng lập luận với `bed_occupancy()` ở trên.
    #
    # ĐỌC TRƯỚC KHI SỬA — ba bảng spec yêu cầu NAY ĐÃ CÓ (30/07/2026).
    # `fact_thu_ngan`, `fact_ke_hoach_doanh_thu`, `dim_doi_tuong_thanh_toan` được
    # khai cùng đợt dựng lại M06 và có trong `contract/ingest_tables.json`. Tầng
    # silver bên dưới vì thế KHÔNG còn là code chờ: nó chạy thật ngay khi luồng
    # ingest nạp xong, và nó thắng.
    #
    # ⚠️ BA CÂU SILVER Ở ĐÂY TỪNG ĐOÁN SAI SCHEMA, đã sửa cùng đợt — ghi lại vì đó
    # đúng là cái giá của việc viết trước bảng:
    #     `f.time_thanh_toan`      → KHÔNG có cột đó; fact khoá theo `date_key`
    #     `f.la_doanh_thu = 1`     → cột kiểu BOOLEAN, so với số là LỖI KIỂU, hỏng
    #                                cả câu chứ không phải lệch số
    #     `k.date_key` / `k.doanh_thu_ke_hoach` → kế hoạch chỉ có cấp THÁNG
    #                                (`thang_key` YYYYMM, `ke_hoach_doanh_thu`)
    # Cả ba đều bị `query_or` nuốt thành None, nên tầng gold vẫn trả số và không có
    # gì báo — tức là "code chờ sẵn" đã im lặng hỏng suốt từ lúc viết.
    #
    # Mỗi truy vấn doanh thu vẫn giữ HAI TẦNG, thử theo thứ tự:
    #   1. SILVER — luồng ingest của ta, cùng bảng và cùng điều kiện `la_doanh_thu`
    #      mà M06 dùng, nên tile dashboard khớp màn M06.
    #   2. GOLD — mart partner (`mart_revenue_daily`,
    #      `mart_revenue_by_service_object`). Giữ làm DỰ PHÒNG cho môi trường chưa
    #      nạp luồng ingest. Khác M06: module đó đã BỎ HẲN tầng gold (xem
    #      `TaiChinhSources`) vì màn chi tiết không được phép trộn hai nguồn; tile
    #      tổng quan thì thà có số cũ của mart còn hơn trắng bảng.
    #
    # `ke_hoach_ngay()` KHÔNG có tầng gold: không mart nào của partner chứa kế hoạch
    # doanh thu. Chưa nạp `fact_ke_hoach_doanh_thu` thì nó trả None và service rơi về
    # `data.REVENUE_SUMMARY['plan_billion']` (mock) — có ghi rõ trên nhãn card.

    # ── Tầng 1: silver (luồng ingest của ta — nguồn CHÍNH từ 30/07/2026) ─────
    def _silver_doanh_thu_ngay(self, moc: str) -> float | None:
        """Doanh thu của một ngày từ `fact_thu_ngan`. None nếu bảng chưa có.

        `moc` là biểu thức DATE (thường `current_date`); fact khoá theo `date_key`
        kiểu YYYYMMDD nên phải quy đổi bằng `format_datetime`, không so trực tiếp.
        """
        if not self._co_bang(self.silver, "fact_thu_ngan"):
            return None
        rows = self._q(
            f"SELECT sum(f.thanh_tien) AS doanh_thu "
            f"FROM {self.silver.table('fact_thu_ngan')} f "
            f"WHERE {DOANH_THU} "
            f"  AND f.date_key = {self._date_key(moc)}", None)
        return float(rows[0]["doanh_thu"]) if rows and rows[0]["doanh_thu"] else None

    def _silver_theo_doi_tuong(self, moc: str) -> list[dict]:
        """Cơ cấu doanh thu theo đối tượng thanh toán — đúng câu SQL trong spec,
        chỉ đổi cách lọc ngày (spec dùng `dim_date.date_key = @today`; ở đây lọc
        thẳng trên cột thời gian của fact để không phụ thuộc một dim nữa cũng chưa
        chắc có mặt).

        `ty_le_pct` tính bằng window `SUM(SUM(...)) OVER ()` như spec, chứ không
        chia lại ở Python: giữ đúng công thức spec ở đúng nơi spec đặt nó.
        """
        if not self._co_bang(self.silver, "fact_thu_ngan"):
            return []
        return self._q(
            f"SELECT dt.ten_doi_tuong, "
            f"       sum(f.thanh_tien) AS doanh_thu, "
            f"       round(100.0 * sum(f.thanh_tien) "
            f"             / nullif(sum(sum(f.thanh_tien)) OVER (), 0), 1) AS ty_le_pct "
            f"FROM {self.silver.table('fact_thu_ngan')} f "
            f"JOIN {self.silver.table('dim_doi_tuong_thanh_toan')} dt "
            f"     ON f.doi_tuong_key = dt.doi_tuong_key "
            f"WHERE {DOANH_THU} "
            f"  AND f.date_key = {self._date_key(moc)} "
            f"GROUP BY dt.ten_doi_tuong "
            f"ORDER BY doanh_thu DESC", [])

    # ── Tầng 2: gold mart partner (nguồn thật hôm nay, giống M06) ────────────
    def _gold_doanh_thu_ky(self) -> dict | None:
        """Doanh thu CỘNG DỒN CẢ KỲ của mart, kèm ngày đầu–cuối kỳ.

        Cố ý KHÔNG lấy `ORDER BY date_key DESC LIMIT 1` (ngày mới nhất) như bản đầu.
        Hai lý do, cả hai đều đã kiểm trên mart thật của .60:

        1. ĐUÔI KỲ LÀ NGÀY CỤT. Ba ngày cuối của `mart_revenue_daily` lần lượt là
           868.900 · 3.103.976 · 50.861 VND, trong khi ngày thường ~700–800 TRIỆU.
           Lấy ngày mới nhất ra 50.861 đ → card hiện "0.0 tỷ" trông như hỏng. Đây
           đúng bẫy "ngày mới nhất bị cắt giữa chừng" mà `m02/common/repository.py`
           ghi lại; nhưng ở đây LOẠI TRỪ MỘT ngày cuối cũng không đủ vì cụt tới ba
           ngày, nên không dùng được mẹo max(date_key) - 1 của m02.

        2. PHẢI KHỚP KỲ VỚI BIỂU ĐỒ. `mart_revenue_by_service_object` KHÔNG có cột
           ngày — nó là tổng CỘNG DỒN cả kỳ (66.0 tỷ, 2022-01-17 → 2026-06-12), không
           scope được về một ngày. Nếu card lấy một ngày mà biểu đồ cạnh nó cộng cả
           kỳ thì hai widget nói hai con số không so được với nhau. Cộng dồn cả kỳ ở
           card làm hai bên khớp đúng một số.

        Ngày đầu–cuối trả kèm để service ghi rõ "kỳ dữ liệu dd/mm–dd/mm" lên nhãn —
        card này KHÔNG phải doanh thu hôm nay khi rơi về gold, và nhãn phải nói thế.
        """
        rows = self._q(
            f"SELECT sum(doanh_thu) AS doanh_thu, "
            f"       min(date_key) AS tu, max(date_key) AS den "
            f"FROM {self.gold.table('mart_revenue_daily')}", None)
        return rows[0] if rows else None

    def doanh_thu_theo_ngay(self) -> dict:
        """Doanh thu TỪNG NGÀY của cả kỳ — nguồn của drawer /revenue-daily.

        Trả trọn kỳ (mart hiện có 115 ngày), service lọc khoảng ngày + cắt trang tại
        chỗ. Kéo trọn về là có chủ ý: phần tổng hợp của drawer phải cộng trên CÙNG
        MỘT tập với bảng, nếu lọc dưới SQL thì tổng lại phải hỏi thêm một câu và hai
        con số có đường để lệch nhau.

        Hai tầng như mọi truy vấn doanh thu khác: silver `fact_thu_ngan` (bảng spec
        yêu cầu, chưa tồn tại) trước, rồi mart partner `mart_revenue_daily`. Trả
        `{items, nguon}` để front-end gắn nhãn nguồn.

        `phan_bhyt` / `phan_benh_nhan` chỉ mart mới có; đường silver để None và
        front-end hiện '—' thay vì 0 — 0 đồng BHYT là một khẳng định, None là "không
        biết", và hai thứ đó khác nhau.

        `phan_bh_tu_nhan` CHỈ ĐƯỜNG SILVER CÓ. Mart partner không tách bảo hiểm tư
        nhân (hợp đồng của họ không có cột đó), nên rơi về gold thì trường này None
        và front-end phải hiện '—', KHÔNG hiện 0 — cùng lập luận vừa nói.
        """
        if not self._co_bang(self.silver, "fact_thu_ngan"):
            return self._gold_theo_ngay() if GOLD_FALLBACK else {"items": [], "nguon": "silver"}

        rows = self._q(
            f"SELECT CAST(f.date_key AS varchar) AS ngay, "
            f"       sum(f.thanh_tien) AS doanh_thu, "
            # Silver CÓ hai cột này (`bhyt_tra` / `bn_tra`), khác hẳn lúc câu này
            # còn là code chờ và phải trả NULL. Trả số thật thì drawer không còn
            # phải hiện '—' ở hai cột chỉ vì nguồn là silver.
            # QUỸ BHYT ≠ BẢO HIỂM TƯ NHÂN — tách 03/08/2026. Trước đó `bhyt_tra`
            # gộp cả hai, nên cột "Phần BHYT" của drawer báo 167,06 triệu trong khi
            # biểu đồ "Phân loại doanh thu" cạnh đó báo nhóm BHYT 107,91 triệu, và
            # không ai giải thích được chênh lệch.
            #
            # ⚠️ HỎI `co_cot` TRƯỚC, ĐỪNG CHỈ `coalesce`: cột chỉ ra đời khi ingest
            # ghi lần đầu, và dữ liệu đối tác thì KHÔNG BAO GIỜ có nó. Nhắc tên một
            # cột chưa tồn tại là Trino hỏng CẢ CÂU ngay ở bước phân giải tên —
            # `coalesce` không cứu được — rồi `query_or` nuốt lỗi và drawer lặng lẽ
            # bỏ số thật hôm nay để hiện mart cũ. Đã xảy ra đúng như vậy 03/08/2026.
            f"       sum(f.bhyt_tra) AS phan_bhyt, "
            f"       {self._cot_bh_tu()} AS phan_bh_tu_nhan, "
            f"       sum(f.bn_tra) AS phan_benh_nhan, "
            f"       CAST(count(*) AS integer) AS so_chi_dinh "
            f"FROM {self.silver.table('fact_thu_ngan')} f "
            f"WHERE {DOANH_THU} "
            f"GROUP BY f.date_key "
            f"ORDER BY 1 DESC", [])
        if rows:
            return {"items": rows, "nguon": "silver"}
        return self._gold_theo_ngay() if GOLD_FALLBACK else {"items": [], "nguon": "silver"}

    def _gold_theo_ngay(self) -> dict:
        """Doanh thu từng ngày từ mart partner — tầng 2 của `doanh_thu_theo_ngay`."""
        rows = self._q(
            f"SELECT CAST(date_key AS varchar) AS ngay, doanh_thu, "
            f"       phan_bhyt, phan_benh_nhan, "
            f"       CAST(so_chi_dinh AS integer) AS so_chi_dinh "
            f"FROM {self.gold.table('mart_revenue_daily')} "
            f"ORDER BY date_key DESC", [])
        return {"items": rows, "nguon": "gold" if rows else "mock"}

    def _gold_theo_doi_tuong(self) -> list[dict]:
        """Cơ cấu doanh thu theo đối tượng — mart M06 vẫn đọc. Mart không có sẵn
        tỷ lệ %, nên `ty_le_pct` do service tính từ tổng."""
        return self._q(
            f"SELECT ten_doi_tuong, doanh_thu "
            f"FROM {self.gold.table('mart_revenue_by_service_object')} "
            f"ORDER BY doanh_thu DESC", [])

    # ── API của repository ───────────────────────────────────────────────────
    def doanh_thu(self) -> dict | None:
        """{doanh_thu, nguon, tu, den} — silver trước, gold sau, None nếu cả hai im.

        `nguon` quyết định Ý NGHĨA của `doanh_thu`, service PHẢI đọc nó:
          * "silver" → doanh thu HÔM NAY (tu = den = None). So được với kế hoạch ngày.
          * "gold"   → doanh thu CỘNG DỒN CẢ KỲ tu→den. KHÔNG so được với kế hoạch
            ngày; đem chia cho kế hoạch một ngày là chỗ đã sinh ra nhãn vô nghĩa
            "0% KH ngày" ở bản đầu.
        """
        dt = self._silver_doanh_thu_ngay("current_date")
        if dt is not None:
            return {"doanh_thu": dt, "nguon": "silver", "tu": None, "den": None}
        if not GOLD_FALLBACK:
            return None
        row = self._gold_doanh_thu_ky()
        if row and row.get("doanh_thu"):
            return {"doanh_thu": float(row["doanh_thu"]), "nguon": "gold",
                    "tu": row.get("tu"), "den": row.get("den")}
        return None

    def theo_doi_tuong(self) -> dict:
        """{items, nguon} — items là list dòng thô, service lo tỷ lệ và làm tròn."""
        rows = self._silver_theo_doi_tuong("current_date")
        if rows:
            return {"items": rows, "nguon": "silver"}
        if not GOLD_FALLBACK:
            return {"items": [], "nguon": "silver"}
        rows = self._gold_theo_doi_tuong()
        if rows:
            return {"items": rows, "nguon": "gold"}
        return {"items": [], "nguon": "mock"}

    def ke_hoach_ngay(self) -> float | None:
        """Kế hoạch doanh thu của hôm nay. Không có tầng gold — xem docstring module.

        ⚠️ KẾ HOẠCH CHỈ CÓ CẤP THÁNG. `fact_ke_hoach_doanh_thu` khoá theo
        `thang_key` (YYYYMM), KHÔNG có dòng nào cho một ngày — spec ghi rõ kế hoạch
        ngày phải suy ra bằng cách chia đều cho số ngày trong tháng. Bản đầu của
        câu này hỏi `k.date_key = current_date`, tức hỏi một cột không tồn tại; lỗi
        bị `query_or` nuốt nên card lặng lẽ rơi về kế hoạch mock suốt.

        Chia đều là XẤP XỈ, không phải con số Phòng TCKT giao — service phải nói ra
        điều đó trên nhãn (M06 làm đúng như vậy ở card "Doanh thu hôm nay").
        """
        if not self._co_bang(self.silver, "fact_ke_hoach_doanh_thu"):
            return None
        rows = self._q(
            f"SELECT sum(k.ke_hoach_doanh_thu) "
            f"       / CAST(day(last_day_of_month(current_date)) AS double) AS ke_hoach "
            f"FROM {self.silver.table('fact_ke_hoach_doanh_thu')} k "
            f"WHERE k.thang_key = CAST(format_datetime(current_date, 'yyyyMM') AS integer)",
            None)
        return float(rows[0]["ke_hoach"]) if rows and rows[0]["ke_hoach"] else None

    # ══ LƯỢT KHÁM & BỆNH NHÂN NỘI TRÚ ═══════════════════════════════════════
    # Cũng đặt ở base vì mỗi câu được dùng bởi HAI nghiệp vụ: card KPI và phần
    # TỔNG HỢP của drawer drill-down mở ra từ chính card đó. Người dùng bấm tile
    # "Lượt khám hôm nay: 46" thì dải tổng hợp trong drawer phải nói 46 — hai câu
    # SQL riêng là cách nhanh nhất để tile nói 46 mà drawer nói 45.
    def luot_kham(self) -> dict | None:
        """Lượt khám hôm nay và cùng thời điểm hôm qua — MỘT câu, hai cột.

        Gộp hai mốc vào một câu thay vì hỏi hai lần: hai lượt truy vấn cách nhau
        vài trăm ms thì `current_timestamp` của chúng khác nhau, và tỷ lệ tăng
        trưởng được tính từ hai mốc lệch nhau — sai không nhiều nhưng sai theo cách
        không tái hiện được, loại lỗi tệ nhất để đi tìm.

        count(DISTINCT so_kham_benh_id) — spec ghi "số bản ghi không trùng lặp".
        """
        return self._one(
            f"SELECT count(DISTINCT CASE WHEN {self._ngay('time_dang_ky_kham')} = current_date "
            f"                           THEN so_kham_benh_id END) AS hom_nay, "
            f"       count(DISTINCT CASE WHEN {self._cung_thoi_diem_hom_qua} "
            f"                           THEN so_kham_benh_id END) AS hom_qua "
            f"FROM {self.silver.table('fact_kham_chua_benh')}")

    def noi_tru(self) -> dict | None:
        """BN nội trú đang nằm + số nhập viện trong ngày — MỘT câu, hai cột.

        * `dang_nam`  = đợt điều trị CHƯA ra viện (`time_ra_vien IS NULL`) — đúng
          điều kiện spec ghi. Ở fact NÀY (`fact_dieu_tri`, một dòng một đợt điều
          trị) `time_ra_vien IS NULL` là hợp lệ; đừng nhầm với bẫy `ngayra IS NULL`
          của `fact_bed_stay` bên warehouse partner mà `m02/common/repository.py`
          cảnh báo — bảng đó một dòng một LẦN NẰM GIƯỜNG và có bản ghi rác.
        * `nhap_hom_nay` = đợt có `time_nhap_vien_dt` trong ngày hôm nay. Spec viết
          `>= Current day`; với mốc "hôm nay" thì `date(...) = current_date` là
          tương đương và không lỡ đếm cả đợt nhập viện của tương lai nếu dữ liệu
          test có ngày lệch.
        """
        ts = self.silver.ts("time_nhap_vien_dt")
        return self._one(
            f"SELECT count(DISTINCT CASE WHEN time_ra_vien IS NULL "
            f"                           THEN luot_dieu_tri_id END) AS dang_nam, "
            f"       count(DISTINCT CASE WHEN date({ts}) = current_date "
            f"                           THEN luot_dieu_tri_id END) AS nhap_hom_nay "
            f"FROM {self.silver.table('fact_dieu_tri')}")

    def _one(self, sql: str) -> dict | None:
        """Chạy câu trả về đúng 1 dòng. None khi Trino chưa trả lời → giữ mock."""
        rows = self._q(sql, None)
        return rows[0] if rows else None
