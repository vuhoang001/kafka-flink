"""Khai báo các NGUỒN DỮ LIỆU (data source) dưới dạng object đổi được.

Trước đây tên schema (`iceberg.hdos_silver`, `polaris_silver.hdos_dm`, …) và cách
xử lý cột thời gian nằm rải rác trong router. Gom về đây thành `Source` để:
  - đọc phát hiểu nguồn nào là gì,
  - đổi nguồn qua ENV mà không sửa SQL,
  - repository nhận Source qua tham số → thay nguồn/không cần Trino khi test.

Một `Source` = tên schema đủ (catalog.namespace) + kiểu cột thời gian:
  time_is_varchar=True  → cột time_* là VARCHAR ISO-8601 ("2026-07-20T09:17:04"),
                          phải from_iso8601_timestamp trước date()/date_diff().
  time_is_varchar=False → timestamp thật (iceberg) → dùng thẳng.
"""

import os
from dataclasses import dataclass

from app.shared import gold


@dataclass(frozen=True)
class Source:
    schema: str
    time_is_varchar: bool = False

    def table(self, name: str) -> str:
        """Tên bảng đủ: '<schema>.<name>'."""
        return f"{self.schema}.{name}"

    def ts(self, col: str) -> str:
        """Biểu thức timestamp từ một cột time_*.

        Nguồn varchar → from_iso8601_timestamp(nullif(col, '')): nullif để chuỗi
        rỗng thành NULL thay vì làm hàm parse ném lỗi cả câu. Nguồn timestamp →
        trả nguyên cột.
        """
        return f"from_iso8601_timestamp(nullif({col}, ''))" if self.time_is_varchar else col


@dataclass(frozen=True)
class KcbSources:
    """Bộ nguồn cho module Khám chữa bệnh (m01). Đổi từng nguồn độc lập."""

    silver: Source          # silver luồng ingest (iceberg) — timestamp thật
    silver_dm: Source       # nguồn cho các drawer phân trang (đổi qua ENV)
    polaris_silver: Source  # mart SILVER partner — cột thời gian varchar
    dm: Source              # data mart đã tổng hợp (polaris.hdos_dm)


def _flag(name: str) -> bool:
    return os.environ.get(name, "0") == "1"


def default_kcb_sources() -> KcbSources:
    """Dựng bộ nguồn m01 từ ENV (mặc định giữ đúng cấu hình cũ của router)."""
    silver = Source(
        # Default trỏ catalog Polaris .66. Catalog `iceberg` cũ đã gỡ cùng
        # iceberg-rest, để default trỏ vào đó là hỏng ngầm khi thiếu biến.
        os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
        time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
    )
    return KcbSources(
        silver=silver,
        # Mặc định cắm vào chính silver luồng ingest (dữ liệu mới nhất). Muốn quay
        # về mart partner: HDOS_SILVER_DM_SCHEMA=polaris_silver.hdos_dm +
        # HDOS_SILVER_DM_TIME_VARCHAR=1.
        silver_dm=Source(
            os.environ.get("HDOS_SILVER_DM_SCHEMA", silver.schema),
            time_is_varchar=_flag("HDOS_SILVER_DM_TIME_VARCHAR"),
        ),
        # /clinic-rooms đọc cố định mart partner (cột thời gian varchar).
        polaris_silver=Source(
            os.environ.get("HDOS_POLARIS_SILVER_SCHEMA", "polaris_silver.hdos_dm"),
            time_is_varchar=True,
        ),
        # Mart đã tổng hợp: ngay là DATE, cho_tb_phut precomputed — các endpoint DM
        # tự viết from_iso8601_timestamp cho cột time_* nên cờ ở đây không dùng tới.
        dm=Source(gold.DM, time_is_varchar=True),
    )


@dataclass(frozen=True)
class ClsSources:
    """Bộ nguồn cho module Cận lâm sàng — XN + CĐHA (m03).

    Hai nguồn, hai vai trò khác hẳn nhau:

    * `gold` — mart đã tổng hợp của partner (`mart_lab_kpi`, `mart_radiology_kpi`)
      trong `hdos_dw`. ĐANG LÀ NGUỒN THẬT DUY NHẤT của m03: hai card đầu của
      /lab/kpis và /radiology/kpis cùng hai endpoint /*/kpi-daily đều đọc từ đây.
    * `silver` — luồng ingest của TA (`fact_ket_qua_xn`, `fact_cdha`,
      `dim_xet_nghiem`, `dim_nguong_critical`, `dim_trang_thai_cls`…). CHƯA nghiệp
      vụ nào dùng, khai sẵn vì đây mới là nơi tính được critical values và TAT thật
      theo từng chỉ số — mart partner chỉ có số tổng theo ngày. Các endpoint còn
      lại của m03 vẫn trả mock cho tới khi chuyển sang nguồn này.

    Dùng CHUNG biến `HDOS_SILVER_SCHEMA` với m01/m02 để ba module không trỏ lệch.
    """

    gold: Source    # mart CLS của partner (polaris.hdos_dw) — số tổng theo ngày
    silver: Source  # silver luồng ingest — timestamp thật, chi tiết từng ca


def default_cls_sources() -> ClsSources:
    """Dựng bộ nguồn m03 từ ENV.

    `gold` trùng đúng nơi router cũ vẫn đọc: trước đây SQL viết tên bảng TRƠN
    (`FROM mart_lab_kpi`) nên Trino tự ghép catalog/schema mặc định của session
    (polaris.hdos_dw). Ở đây ghi tên ĐỦ — cùng một bảng, nhưng đọc code là thấy
    ngay nguồn, và đổi được qua ENV mà không sửa SQL.
    """
    return ClsSources(
        gold=Source(gold.GOLD, time_is_varchar=False),
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
    )


@dataclass(frozen=True)
class PhauThuatSources:
    """Bộ nguồn cho module Phẫu thuật & Gây mê (m04).

    * `silver` — luồng ingest của TA: `fact_phau_thuat`, `fact_vat_tu_phau_thuat`
      + các dim M04 (`dim_phong_mo`, `dim_trang_thai_phong_mo`, `dim_tai_bien`,
      `dim_tu_vong`, `dim_vat_tu`, `dim_dvt`). Đây là nguồn của gần như toàn bộ
      m04: mọi widget phòng mổ / ca mổ / vật tư đều đọc từ đây.
    * `gold` — mart `mart_surgery_stats` của partner, tổng hợp theo KHOA. Chỉ
      /stats-by-department dùng: fact chi tiết tính được, nhưng mart đã có sẵn và
      đó là con số hai bên vẫn đối chiếu với nhau.

    Dùng CHUNG `HDOS_SILVER_SCHEMA` với m01/m02/m03 — bốn module không được trỏ lệch.
    """

    gold: Source    # mart tổng hợp theo khoa của partner
    silver: Source  # silver luồng ingest — chi tiết từng ca mổ


def default_phau_thuat_sources() -> PhauThuatSources:
    """Dựng bộ nguồn m04 từ ENV."""
    return PhauThuatSources(
        gold=Source(gold.GOLD, time_is_varchar=False),
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
    )


@dataclass(frozen=True)
class ChuoiCungUngSources:
    """Bộ nguồn cho module Chuỗi cung ứng — kho thuốc & VTYT (m07).

    * `silver` — luồng ingest của TA: `fact_ton_kho_snapshot` + `dim_thuoc_vtyt`,
      `dim_kho`, `dim_phan_nhom_abc`, `dim_phan_nhom_ven`. Nguồn của TOÀN BỘ phần
      tồn kho: 4 card KPI, bảng danh sách, drawer chi tiết mặt hàng.
    * `gold` — warehouse HIS của partner (`hdos_dw`). Ba endpoint kế thừa
      `/inventory-real`, `/pharmacy-revenue`, `/consumption` đọc từ đây
      (`mart_inventory_status`, `mart_pharmacy_revenue`, `mart_drug_consumption`).

    HAI NGUỒN NÀY KHÔNG JOIN ĐƯỢC VỚI NHAU. Khoá mặt hàng lệch hẳn: silver dùng
    `ma_thuoc_vtyt` ('T0001'), còn `dim_medicine` của partner dùng `medicineid`
    kiểu số — đúng kiểu lệch `patientid` vs `ma_benh_nhan` đã ghi ở
    `app/shared/gold.py`. Nối hai bên phải qua bảng ánh xạ, chưa có ai dựng.

    Dùng CHUNG `HDOS_SILVER_SCHEMA` với m01/m02/m03/m04 — năm module không được
    trỏ lệch nhau.
    """

    gold: Source    # warehouse + mart dược của partner
    silver: Source  # silver luồng ingest — tồn kho theo lô × kho × ngày


def default_chuoi_cung_ung_sources() -> ChuoiCungUngSources:
    """Dựng bộ nguồn m07 từ ENV."""
    return ChuoiCungUngSources(
        gold=Source(gold.GOLD, time_is_varchar=False),
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
    )


@dataclass(frozen=True)
class ChatLuongSources:
    """Bộ nguồn cho module Chất lượng & An toàn người bệnh (m10).

    CHỈ MỘT NGUỒN, và đó là điều đáng nói: khác m02/m03/m04/m07 — những module có
    thêm `gold` là mart của partner — M10 KHÔNG có gì bên phía partner để đọc.
    Warehouse HIS chứa hoạt động khám chữa bệnh; còn 83 tiêu chí chất lượng, giám
    sát nhiễm khuẩn và sổ sự cố y khoa là dữ liệu do PHÒNG QLCL và PHÒNG KSNK tự
    nộp theo kỳ, không suy ra được từ HIS. Vì thế toàn bộ m10 sống trên silver
    luồng ingest của ta.

    ĐÃ BỎ endpoint `/surgery-safety` (đọc `mart_surgery_stats` của partner) trong
    cùng đợt này: không consumer nào gọi nó — front-end M10 chỉ đọc /kpis,
    /byt-criteria, /hai, /incidents. An toàn phẫu thuật theo khoa đã có ở
    `/api/v1/m04/stats-by-department`, đúng module của nó. Giữ hai bản sao của
    cùng một con số ở hai module là cách chắc chắn nhất để chúng trôi khác nhau.

    Dùng CHUNG `HDOS_SILVER_SCHEMA` với m01/m02/m03/m04/m07 — sáu module không
    được trỏ lệch nhau.
    """

    silver: Source  # silver luồng ingest — 6 dim + 3 fact của M10


def default_chat_luong_sources() -> ChatLuongSources:
    """Dựng bộ nguồn m10 từ ENV."""
    return ChatLuongSources(
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
    )


@dataclass(frozen=True)
class TaiChinhSources:
    """Bộ nguồn cho module Tài chính — doanh thu · viện phí · hồ sơ BHYT (m06).

    CHỈ MỘT NGUỒN, giống m10 và vì một lý do gần giống: từ 30/07/2026 toàn bộ M06
    sống trên silver luồng ingest (`fact_thu_ngan`, `fact_ke_hoach_doanh_thu`,
    `fact_ra_soat_ho_so_bhyt`, `fact_chi_dinh_dich_vu` + 5 dim mới).

    ĐÃ BỎ HẲN NGUỒN `gold` mà module này từng đọc (`mart_revenue_daily`,
    `mart_revenue_by_service_object`, `mart_revenue_by_department`,
    `mart_insurance_summary`). Đó là mart doanh thu của partner, và giữ lại sẽ tạo
    HAI nguồn doanh thu song song cho cùng một màn hình — cách chắc chắn nhất để
    hai con số trôi khác nhau. Ba khác biệt khiến chúng không thể hoà làm một:

      * KHOÁ KHÔNG KHỚP. Mart dùng `patientid` / `departmentname` của HIS partner,
        silver dùng `ma_benh_nhan` / `ma_phong_ban` — đã kiểm, 0 dòng trùng (xem
        `app/shared/gold.py`).
      * MART LÀ TỔNG CỘNG DỒN CẢ KỲ, không có cột ngày ở
        `mart_revenue_by_service_object`; card "doanh thu hôm nay" không cắt được.
      * ĐUÔI KỲ CỦA MART LÀ NGÀY CỤT (3 ngày cuối lần lượt 868.900 · 3.103.976 ·
        50.861 VND so với ~700 triệu/ngày thường) — lấy ngày mới nhất ra "0,0 tỷ".

    Executive Dashboard VẪN giữ cả hai tầng (silver trước, mart sau) vì nó phải
    hiện được số ngay cả khi luồng ingest chưa nạp — xem `ExecutiveSources`.

    Dùng CHUNG `HDOS_SILVER_SCHEMA` với m01/m02/m03/m04/m07/m10 — bảy module không
    được trỏ lệch nhau.
    """

    silver: Source  # silver luồng ingest — 5 dim + 4 fact của M06


def default_tai_chinh_sources() -> TaiChinhSources:
    """Dựng bộ nguồn m06 từ ENV."""
    return TaiChinhSources(
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
    )


@dataclass(frozen=True)
class NhanSuSources:
    """Bộ nguồn cho module Nhân sự & Credentialing (m09).

    CHỈ MỘT NGUỒN, giống m06 và m10, và vì cùng loại lý do: hồ sơ nhân sự, chứng
    chỉ hành nghề, giờ CME và lịch trực là dữ liệu do PHÒNG TCCB quản lý và nộp
    theo kỳ — warehouse HIS của partner chứa hoạt động khám chữa bệnh, không chứa
    bằng cấp của nhân viên. Không có mart nào bên kia để đọc.

    ĐÃ BỎ `mart_staff_workload` mà router cũ đọc ở `/workload`: đó là mart khối
    lượng công việc của partner, khoá theo `ho_ten` (CHUỖI TÊN NGƯỜI) chứ không
    theo `ma_nhan_vien` — nối sang `dim_nhan_vien` của ta bằng tên là cách chắc
    chắn nhất để hai người trùng tên gộp làm một, và để một người đổi cách viết
    dấu là biến mất khỏi báo cáo. Không consumer nào gọi endpoint đó (front-end
    M09 chỉ đọc /kpis, /staff, /credentials/expiring).

    BỐN DIM DÙNG CHUNG, KHÔNG KHAI RIÊNG: `dim_nhan_vien`, `dim_phong_ban`,
    `dim_date`, `dim_time` là bảng của bộ chung — M09 đọc lại chứ không nạp bản
    thứ hai. Nhờ vậy số nhân sự ở đây khớp đúng những bác sĩ mà M01–M04 gán vào
    lượt khám và ca mổ.

    Dùng CHUNG `HDOS_SILVER_SCHEMA` với m01/m02/m03/m04/m06/m07/m10 — tám module
    không được trỏ lệch nhau.
    """

    silver: Source  # silver luồng ingest — 4 dim + 3 fact của M09


def default_nhan_su_sources() -> NhanSuSources:
    """Dựng bộ nguồn m09 từ ENV."""
    return NhanSuSources(
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
    )


@dataclass(frozen=True)
class ExecutiveSources:
    """Bộ nguồn cho Executive Dashboard (màn tổng hợp toàn viện).

    ĐIỂM KHÁC MỌI MODULE KHÁC: màn này KHÔNG có dim/fact riêng của nó. Nó chỉ TỔNG
    HỢP LẠI những bảng các module nghiệp vụ đã nạp — `fact_kham_chua_benh` (M01),
    `fact_giuong_thay_doi` + `fact_dieu_tri` + `dim_phong_ban` (M02),
    `fact_thu_ngan` (M06). Vì thế đừng thêm bảng mới cho nó: chỗ nào cần số mới thì
    bảng phải sinh ra ở module chủ của nghiệp vụ đó, dashboard đọc lại.

    Hai bảng M02 KHÔNG thay thế nhau: `fact_giuong_thay_doi` đếm GIƯỜNG (công suất
    giường, BOR), `fact_dieu_tri` đếm BỆNH NHÂN (card "BN nội trú"). Dùng lẫn là
    chỗ đã làm tile BOR trên dashboard lệch tile cùng tên ở M02 — xem
    `modules/dashboard/common/repository.py: bed_occupancy`.

    * `silver` — luồng ingest của TA, nguồn CHÍNH của cả 4 widget. Dùng CHUNG biến
      `HDOS_SILVER_SCHEMA` với m01/m02/m03/m04/m07/m10 — bảy module không được
      trỏ lệch nhau, nếu không tile trên dashboard sẽ nói khác màn chi tiết mà
      không ai hiểu tại sao.
    * `gold` — warehouse HIS + mart của partner. CHỈ phần doanh thu dùng, và dùng
      như NGUỒN DỰ PHÒNG: ba bảng doanh thu mà spec đặt tên (`fact_thu_ngan`,
      `fact_ke_hoach_doanh_thu`, `dim_doi_tuong_thanh_toan`) HIỆN CHƯA CÓ trong
      `contract/ingest_tables.json` — chưa nghiệp vụ nào nạp chúng. Cho tới lúc
      có, hai widget doanh thu rơi về `mart_revenue_daily` /
      `mart_revenue_by_service_object` — đúng nguồn màn M06 vẫn đọc, nên số trên
      dashboard khớp M06 thay vì khớp mock.
    """

    silver: Source  # luồng ingest — nguồn chính của cả 4 widget
    gold: Source    # mart partner — dự phòng cho 2 widget doanh thu (như M06)


def default_executive_sources() -> ExecutiveSources:
    """Dựng bộ nguồn Executive Dashboard từ ENV."""
    return ExecutiveSources(
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
        gold=Source(gold.GOLD, time_is_varchar=False),
    )


@dataclass(frozen=True)
class NoiTruSources:
    """Bộ nguồn cho module Giường bệnh & Nội trú (m02).

    Khác m01 ở CHỖ ĐỌC: m01 sống trên luồng ingest của ta (silver/hdos_dm), còn
    m02 sống trên WAREHOUSE HIS của partner (`hdos_dw`: fact_bed_stay,
    dim_department, mart_inpatient_los) — đó mới là nơi có giường và đợt điều trị.
    """

    gold: Source    # warehouse HIS partner — ngayvao/ngayra là timestamp thật
    dm: Source      # data mart luồng ingest (dự phòng cho các nghiệp vụ lai)
    silver: Source  # silver luồng ingest (HDOS_SILVER_SCHEMA) — giường M02 ta seed


def default_noi_tru_sources() -> NoiTruSources:
    """Dựng bộ nguồn m02 từ ENV. Cùng 2 biến env với `app.shared.gold` nên đổi
    catalog/schema một chỗ là cả dashboard lẫn m02 đi theo."""
    return NoiTruSources(
        gold=Source(gold.GOLD, time_is_varchar=False),
        dm=Source(gold.DM, time_is_varchar=True),
        # Luồng ingest của ta (fact_dieu_tri, dim_giuong_benh…) — timestamp thật.
        # ĐỌC TỪ ENV, không hardcode: catalog `iceberg` (iceberg-rest chạy local)
        # đã gỡ 27/07/2026, silver giờ nằm trên Polaris .66. Hardcode ở đây từng
        # làm /inpatients rơi mock âm thầm rồi FE hỏng vì lệch shape.
        # Dùng CHUNG biến với m01 để hai module không bao giờ trỏ lệch nhau.
        silver=Source(
            os.environ.get("HDOS_SILVER_SCHEMA", "hdos_silver.hdos_silver"),
            time_is_varchar=_flag("HDOS_SILVER_TIME_VARCHAR"),
        ),
    )
