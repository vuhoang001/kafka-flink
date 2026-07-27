"""Truy vấn /lab/sample-pipeline — phễu vòng đời mẫu bệnh phẩm."""

from ...common.repository import BaseClsRepository


class SamplePipelineRepository(BaseClsRepository):
    def funnel(self) -> dict | None:
        """4 bậc phễu tại ngày báo cáo, đếm theo NGÀY CHỈ ĐỊNH.

        Mốc neo là `t_chi_dinh` chứ không phải `t_tra_kq`: phễu phải bám theo LÔ ca
        được chỉ định trong ngày rồi xem chúng đi tới đâu. Neo vào ngày trả kết quả
        thì bậc "Đang thực hiện" (chưa trả kết quả) sẽ luôn bằng 0 — mà đó chính là
        bậc cần nhìn để tìm điểm nghẽn.

        Vì thế các bậc là TÍCH LUỸ, không loại trừ nhau: một ca đã trả kết quả vẫn
        được đếm ở cả `chi_dinh` lẫn `da_lay_mau`. Đúng bản chất phễu — mỗi bậc là
        "đã đi qua được tới đây", nên số phải giảm dần từ trên xuống.
        """
        return self._q_one(
            f"SELECT CAST(count_if(f.t_chi_dinh IS NOT NULL) AS integer) AS chi_dinh, "
            f"       CAST(count_if(f.t_lay_mau IS NOT NULL) AS integer) AS da_lay_mau, "
            f"       CAST(count_if(f.t_thuc_hien IS NOT NULL "
            f"                     AND f.t_tra_kq IS NULL) AS integer) AS dang_thuc_hien, "
            f"       CAST(count_if(f.t_tra_kq IS NOT NULL) AS integer) AS tra_ket_qua "
            f"FROM {self.t('fact_ket_qua_xn')} f "
            f"WHERE date({self.ts('f.t_chi_dinh')}) = "
            f"      {self._ngay_moi_nhat('fact_ket_qua_xn', 't_chi_dinh')}")

    def _q_one(self, sql: str) -> dict | None:
        rows = self._q(sql, None)
        return rows[0] if rows else None
