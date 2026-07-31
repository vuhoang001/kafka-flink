"""Business logic /shift-gaps — danh sách ca trực còn thiếu người.

Spec ghi thẻ "Thiếu ca trực" phải kèm "danh sách khoa đang thiếu" — đây là chỗ
danh sách đó sống, thay vì nhồi vào `trend` của thẻ (một dòng chữ không chứa nổi
7 khoa × 3 ca, và cũng không bấm vào được).
"""


class ShiftGapsService:
    def __init__(self, repo):
        self.repo = repo

    def shift_gaps(self) -> list[dict]:
        rows = self.repo.thieu_ca_truc()
        if rows is None:
            return []
        return [
            {
                "ma_phong_ban": r.get("ma_phong_ban"),
                "ten_phong_ban": r.get("ten_phong_ban") or r.get("ma_phong_ban"),
                "ma_ca_truc": r.get("ma_ca_truc"),
                "ten_ca": r.get("ten_ca") or r.get("ma_ca_truc"),
                "so_dinh_bien": r.get("so_dinh_bien"),
                "so_da_phan_cong": r.get("so_da_phan_cong"),
                "so_thieu": r.get("so_thieu"),
                "ngay_key": r.get("ngay_key"),
                # Thiếu từ 2 người trở lên là ca không thể trực an toàn, không chỉ
                # là "hụt một chân" — tách tone để điều phối nhìn ra ngay ca nào
                # phải xử lý trước.
                "tone": "critical" if int(r.get("so_thieu") or 0) >= 2 else "warning",
            }
            for r in rows
        ]
