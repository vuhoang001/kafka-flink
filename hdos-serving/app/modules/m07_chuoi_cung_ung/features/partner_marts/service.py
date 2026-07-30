"""Business logic 3 endpoint mart partner.

Mỏng có chủ ý: mart đã tổng hợp sẵn, việc duy nhất còn lại là làm sạch `limit` và
trả RỖNG khi không đọc được — KHÔNG rơi về mock. Ba endpoint này vốn đã là số
thật từ trước, thêm fallback mock vào là làm hỏng đúng thứ đang đúng.
"""

from app.shared import gold

from .repository import PartnerMartsRepository

LIMIT_MAC_DINH = 30
LIMIT_TRAN = 200


class PartnerMartsService:
    def __init__(self, repo: PartnerMartsRepository):
        self.repo = repo

    def _limit(self, v: int | None) -> int:
        return gold.safe_limit(v, default=LIMIT_MAC_DINH, maximum=LIMIT_TRAN)

    def inventory_real(self, limit: int | None) -> list[dict]:
        return self.repo.ton_kho_partner(self._limit(limit)) or []

    def pharmacy_revenue(self, limit: int | None) -> list[dict]:
        return self.repo.doanh_thu_duoc(self._limit(limit)) or []

    def consumption(self, limit: int | None) -> list[dict]:
        return self.repo.tieu_thu(self._limit(limit)) or []
