"""Truy vấn /lab/sample-pipeline — phễu vòng đời mẫu bệnh phẩm."""

from ...common.repository import BaseClsRepository


class SamplePipelineRepository(BaseClsRepository):
    def funnel(self) -> dict | None:
        """5 bậc phễu tại ngày báo cáo, đếm theo NGÀY CHỈ ĐỊNH.

        Mốc neo là `t_chi_dinh` chứ không phải `t_tra_kq`: phễu phải bám theo LÔ ca
        được chỉ định trong ngày rồi xem chúng đi tới đâu. Neo vào ngày trả kết quả
        thì bậc "Đang thực hiện" (chưa trả kết quả) sẽ luôn bằng 0 — mà đó chính là
        bậc cần nhìn để tìm điểm nghẽn.

        HAI LOẠI BẬC, ĐỪNG CỘNG LẪN NHAU:
          * MỐC ĐÃ ĐI QUA (tích luỹ): `chi_dinh`, `da_lay_mau`, `tra_ket_qua` — một
            ca đã trả kết quả vẫn được đếm ở cả `chi_dinh` lẫn `da_lay_mau`.
          * HÀNG TỒN tại thời điểm hiện tại (loại trừ nhau): `chua_thuc_hien` (đã
            lấy mẫu, chưa vào máy) và `dang_thuc_hien` (đã vào máy, chưa trả KQ).
            Hai bậc này KHÔNG tích luỹ nên chuỗi số không giảm đều từ trên xuống —
            đó là chủ ý: cộng lại chúng chính là tổng mẫu chưa có kết quả, tức con
            số card "Mẫu đang xử lý" của /lab/kpis, và tách ra để thấy điểm nghẽn
            nằm ở hàng chờ trước máy hay ở trong máy.
        """
        # BẬC ĐƯỢC XẾP THEO "MỐC ĐÃ TỚI CHƯA", không theo "cột điền chưa" — xem
        # `da_xay_ra` / `chua_xay_ra` ở common/repository.py. Đây đúng là câu query
        # đã báo 61 mẫu trả kết quả trong khi thực tế 51: 10 mẫu Vi sinh có
        # `t_tra_kq` của ngày hôm sau vẫn lọt vào bậc cuối, và vì `IS NOT NULL` của
        # chúng cũng làm hỏng vế `t_tra_kq IS NULL` của bậc "Đang thực hiện" nên
        # chúng biến mất khỏi bậc lẽ ra phải chứa chúng. Phễu vẫn cân, vẫn đủ 5 số,
        # nên không có cách nào nhìn ra bằng mắt.
        return self._q_one(
            f"SELECT CAST(count_if({self.da_xay_ra('f.t_chi_dinh')}) AS integer) AS chi_dinh, "
            f"       CAST(count_if({self.da_xay_ra('f.t_lay_mau')}) AS integer) AS da_lay_mau, "
            # Mẫu đã tiếp nhận nhưng chưa chạy máy — hàng chờ TRƯỚC máy xét nghiệm.
            f"       CAST(count_if({self.da_xay_ra('f.t_lay_mau')} "
            f"                 AND {self.chua_xay_ra('f.t_thuc_hien')}) AS integer) AS chua_thuc_hien, "
            f"       CAST(count_if({self.da_xay_ra('f.t_thuc_hien')} "
            f"                 AND {self.chua_xay_ra('f.t_tra_kq')}) AS integer) AS dang_thuc_hien, "
            f"       CAST(count_if({self.da_xay_ra('f.t_tra_kq')}) AS integer) AS tra_ket_qua "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            f"WHERE date({self.ts('f.t_chi_dinh')}) = "
            f"      {self._ngay_neo('fact_ket_qua_xn')}")

    def _q_one(self, sql: str) -> dict | None:
        rows = self._q(sql, None)
        return rows[0] if rows else None
