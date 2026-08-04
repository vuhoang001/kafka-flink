"""Tự kiểm tầng đọc của `app/shared/trino_client`: cache 2 tầng · pool · thử lại.

CHẠY:  python tools/check_query_cache.py          (từ thư mục hdos-serving)
       docker exec hdos-serving python tools/check_query_cache.py

KHÔNG CẦN TRINO, KHÔNG CẦN REDIS — thay `_chay` (hàm gửi SQL đi thật) bằng một hàm
giả đếm số lần bị gọi, và dựng một Redis giả bằng dict. Nhờ vậy chạy được ở bất kỳ
đâu, kể cả trên máy chưa dựng stack, và không đụng vào dữ liệu nào.

VÌ SAO CÓ FILE NÀY. Bốn hành vi dưới đây đều là loại hỏng ÂM THẦM — hỏng mà API vẫn
trả 200, chỉ chậm đi hoặc trả số cũ, nên không có cách nào biết bằng mắt:

  * lỗi bị cache lại → bảng chưa nạp bị đóng đinh là "không có" suốt cả TTL;
  * caller sửa dòng trả về làm bẩn luôn bản trong cache → request sau nhận số đã bị
    bẻ, mà chẳng có log nào;
  * thử lại nhầm cả lỗi SQL → mọi câu sai cú pháp tốn gấp đôi thời gian;
  * Redis chết kéo sập đường đọc, thay vì lặng lẽ rơi về cache trong tiến trình.

Chạy sau mỗi lần sửa `trino_client.py`, và sau khi deploy nếu có đổi cấu hình cache.
"""

import os
import sys
import time

# Cache PHẢI bật thì các nhánh dưới mới có gì để kiểm — đặt trước khi import module.
os.environ.setdefault("HDOS_QUERY_CACHE_TTL", "60")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.shared import trino_client as tc          # noqa: E402

_hong: list[str] = []


def check(dieu_kien, nhan):
    print(("  ĐẠT   " if dieu_kien else "  HỎNG  ") + nhan)
    if not dieu_kien:
        _hong.append(nhan)


def _dem_lan_goi():
    """Hàm giả thay cho `_chay`, trả số thứ tự lần gọi để nhận ra kết quả cũ/mới."""
    dem = {"n": 0}

    def gia(sql):
        dem["n"] += 1
        return [{"v": dem["n"]}]

    return dem, gia


def kiem_l1():
    print("1. Cache L1 (trong tiến trình)")
    tc.cache_clear()
    dem, gia = _dem_lan_goi()
    tc._chay = gia

    a = tc.query("SELECT 1")
    b = tc.query("SELECT 1")
    check(dem["n"] == 1, f"2 lần gọi cùng câu → 1 lần chạm Trino (thực tế {dem['n']})")
    check(a == b, "hai lần trả cùng kết quả")

    a[0]["v"] = 999                      # caller có quyền sửa dòng trả về
    check(tc.query("SELECT 1")[0]["v"] == 1,
          "caller sửa dòng trả về KHÔNG bẻ bản trong cache")

    tc.query("SELECT 2")
    check(dem["n"] == 2, "câu SQL khác thì chạy thật")


def kiem_loi_khong_cache():
    print("2. Lỗi KHÔNG được vào cache")
    tc.cache_clear()
    dem = {"n": 0}

    def gia_loi(sql):
        dem["n"] += 1
        raise ValueError("bảng chưa nạp")

    tc._chay = gia_loi
    for _ in range(3):
        try:
            tc.query("SELECT loi")
        except ValueError:
            pass
    check(dem["n"] == 3,
          f"3 request hỏng → cả 3 đều thử lại, không bị đóng đinh (thực tế {dem['n']})")


def kiem_thu_lai():
    print("3. Thử lại ĐÚNG loại lỗi")
    tc.cache_clear()
    goc = tc._bo_ket_noi
    tc._bo_ket_noi = lambda: None
    try:
        n = {"goi": 0}

        def gia_mang(sql):
            n["goi"] += 1
            if n["goi"] == 1:
                raise OSError("kết nối đứt")
            return [{"ok": True}]

        tc._chay = gia_mang
        r = tc.query("SELECT mang")
        check(r == [{"ok": True}] and n["goi"] == 2,
              "lỗi kết nối (OSError) → mở lại kết nối, thử lại đúng 1 lần")

        tc.cache_clear()
        m = {"goi": 0}

        def gia_sql_sai(sql):
            m["goi"] += 1
            raise ValueError("cú pháp sai")

        tc._chay = gia_sql_sai
        try:
            tc.query("SELECT sai")
        except ValueError:
            pass
        check(m["goi"] == 1, f"lỗi SQL → KHÔNG thử lại (thực tế chạy {m['goi']} lần)")
    finally:
        tc._bo_ket_noi = goc


class _RedisGia:
    """Đủ 4 lệnh mà trino_client dùng tới, lưu trong dict."""

    def __init__(self):
        self.kho = {}

    def get(self, k):
        return self.kho.get(k)

    def set(self, k, v, ex=None):
        self.kho[k] = v

    def scan_iter(self, match=None, count=None):
        return list(self.kho)

    def delete(self, k):
        self.kho.pop(k, None)


class _RedisChet:
    def get(self, k):
        raise RuntimeError("redis chết")

    def set(self, *a, **k):
        raise RuntimeError("redis chết")


def kiem_l2():
    print("4. Cache L2 (dùng chung giữa các worker)")
    url_goc, redis_goc = tc.REDIS_URL, tc._redis
    try:
        # 4a. Không cấu hình Redis thì mọi thứ vẫn chạy, chỉ là không có L2.
        tc.REDIS_URL = ""
        tc._redis = None
        check(tc._redis_client() is None, "không đặt HDOS_REDIS_URL → không có L2")
        tc.cache_clear()
        dem, gia = _dem_lan_goi()
        tc._chay = gia
        tc.query("SELECT khong_l2")
        check(dem["n"] == 1, "thiếu Redis vẫn đọc được bình thường")

        # 4b. Có L2: worker thứ hai (L1 rỗng) phải trúng cache chung.
        tc.REDIS_URL = "redis://gia"
        tc._redis = _RedisGia()
        tc._redis_nghi_toi = 0
        tc.cache_clear()
        dem, gia = _dem_lan_goi()
        tc._chay = gia
        tc.query("SELECT chung")
        tc._cache.clear()                 # giả lập worker khác: L1 rỗng, L2 còn
        r = tc.query("SELECT chung")
        check(dem["n"] == 1,
              f"worker thứ hai trúng L2, KHÔNG chạm Trino (tổng {dem['n']} lần)")
        check(r == [{"v": 1}], "worker thứ hai nhận đúng dữ liệu của worker đầu")

        # 4c. Redis chết giữa chừng: nuốt lỗi, nghỉ một nhịp, KHÔNG tắt vĩnh viễn.
        tc._redis = _RedisChet()
        tc._redis_nghi_toi = 0
        tc._cache.clear()
        r = tc.query("SELECT chung")
        check(r is not None, "Redis chết → vẫn trả được dữ liệu (rơi về L1)")
        check(tc._redis_nghi_toi > time.monotonic(),
              "Redis chết → hẹn giờ thử lại, không tắt vĩnh viễn")
    finally:
        tc.REDIS_URL, tc._redis = url_goc, redis_goc
        tc._redis_nghi_toi = 0


def main():
    goc = tc._chay
    try:
        kiem_l1()
        kiem_loi_khong_cache()
        kiem_thu_lai()
        kiem_l2()
    finally:
        tc._chay = goc
        tc.cache_clear()

    print()
    if _hong:
        print(f"HỎNG {len(_hong)} mục:")
        for x in _hong:
            print("  -", x)
        return 1
    print("TẤT CẢ ĐỀU ĐẠT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
