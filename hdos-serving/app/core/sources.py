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
