"""4 widget CHƯA CÓ NGUỒN — trả dữ liệu mẫu, có GẮN CỜ.

    /purchase-orders  Đơn hàng (PO) đang xử lý
    /vendors          Vendor Scorecard
    /cold-chain       Cold Chain IoT (nhiệt độ tủ)
    /tenders          Gói thầu đang mở

Bốn thứ này KHÔNG nằm trong spec kho thuốc/VTYT và KHÔNG có bảng nào trong luồng
ingest hay trong mart partner sinh ra được chúng:

  · PO / nhà cung cấp / gói thầu — thuộc phần mua sắm, nằm ở phần mềm kế toán -
    mua sắm, chưa nối vào HDOS. Danh mục CÓ `so_qd_thau`/`don_gia_thau` nhưng đó
    là KẾT QUẢ thầu đã chốt, không phải tiến trình đặt hàng.
  · Cold chain — cần IoT/sensor nhiệt độ, cùng nhóm với M08 và M17.

KHÔNG có `repository.py`: không có nguồn thì không có SQL để viết. Đây là khuôn
`features/forecast/` của m01.

VÌ SAO KHÔNG XOÁ HẲN như m03/m04 đã làm: quyết định của chủ dự án — giữ màn hình
đầy đủ cho demo. Đổi lại, MỖI DÒNG mang `_mock: true` để không ai nhầm chúng với
hai nhóm số thật cùng màn hình (tồn kho từ silver, 3 mart partner). Cờ nằm ở TỪNG
DÒNG chứ không phải bọc envelope vì hợp đồng FE hiện tại là MẢNG THUẦN — bọc lại
là vỡ Zod và trắng cả trang.

Zod của FE `strip` key lạ theo mặc định, nên `_mock` đi qua an toàn kể cả với bản
front-end chưa cập nhật.
"""

from ... import data

# Khoá cờ. Đặt tên có gạch dưới đầu cho khớp quy ước cột `_meta` của raw zone
# (`_ingested_at`, `_batch_id`, `_source`): tiền tố `_` = siêu dữ liệu về bản ghi,
# không phải một trường nghiệp vụ.
CO_MOCK = "_mock"


def _gan_co(rows: list[dict]) -> list[dict]:
    """Bản sao mỗi dòng + `_mock: true`.

    Sao chép chứ không sửa tại chỗ: `data.*` là hằng cấp module, sửa tại chỗ thì
    lần gọi thứ hai vẫn đúng nhưng bất kỳ ai import `data.VENDORS` về sau sẽ nhận
    một dict đã bị nhét thêm khoá mà không hiểu từ đâu ra.
    """
    return [{**r, CO_MOCK: True} for r in rows]


class LegacyWidgetsService:
    """Không nhận repository: 4 nghiệp vụ này không có nguồn để đọc."""

    def purchase_orders(self) -> list[dict]:
        return _gan_co(data.PURCHASE_ORDERS)

    def vendors(self) -> list[dict]:
        return _gan_co(data.VENDORS)

    def cold_chain(self) -> list[dict]:
        return _gan_co(data.COLD_CHAIN)

    def tenders(self) -> list[dict]:
        return _gan_co(data.TENDERS)
