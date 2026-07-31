"""Nạp trước song song các truy vấn ĐỘC LẬP của một endpoint.

VẤN ĐỀ. Service viết theo lối tuần tự — card 0 hỏi lượt khám, xong card 1 hỏi
doanh thu, xong card 2 hỏi nội trú… Mỗi câu là một vòng gọi Trino riêng, nên độ
trễ CỘNG DỒN dù các câu chẳng phụ thuộc nhau. Đo `/api/v1/dashboard/kpis` trên .60
ngày 31/07/2026 — 5 câu xếp hàng, câu sau bắt đầu đúng lúc câu trước kết thúc:

    04.116   427ms   lượt khám
    04.550    83ms   doanh thu (silver)
    04.646    88ms   doanh thu (gold)
    04.742   385ms   nội trú
    05.134   397ms   công suất giường
    ─────────────────────────────────
    tổng    1381ms   ← trong khi câu LÂU NHẤT chỉ 427ms

CÁCH LÀM. Không viết lại logic nghiệp vụ — logic đó mang cả đống bẫy đã ghi trong
docstring của từng service, sửa vào là mở lại từng cái một. Thay vào đó gọi TRƯỚC
các truy vấn độc lập một lượt song song để chúng nằm sẵn trong cache của
`trino_client`; đoạn code tuần tự phía sau chạy y nguyên, chỉ khác là mỗi lần hỏi
đều trúng cache. Thời gian endpoint tụt về xấp xỉ câu lâu nhất.

VÌ THẾ HÀM NÀY VÔ NGHĨA KHI CACHE TẮT — `HDOS_QUERY_CACHE_TTL=0` thì nạp trước chỉ
làm CHẠY HAI LẦN mỗi câu. Nên nó tự bỏ qua khi cache tắt, xem `nap_truoc`.
"""

from concurrent.futures import ThreadPoolExecutor

from app.shared.trino_client import cache_enabled


def nap_truoc(*fns):
    """Gọi song song các hàm không đối số, CHỈ để làm nóng cache.

    Bỏ qua giá trị trả về và NUỐT MỌI LỖI: đây thuần tuý là bước tăng tốc, không
    phải đường lấy dữ liệu. Câu nào lỗi ở đây thì đoạn tuần tự phía sau gọi lại và
    xử lý lỗi theo đúng đường cũ của nó (`query_or` → fallback mock), nên không có
    chuyện hàm này nuốt mất một lỗi mà người dùng cần biết.

    Không làm gì khi cache tắt hoặc chỉ có một hàm — xem docstring module.
    """
    if not cache_enabled() or len(fns) < 2:
        return

    with ThreadPoolExecutor(max_workers=len(fns)) as pool:
        for fut in [pool.submit(_nuot_loi, fn) for fn in fns]:
            fut.result()          # chờ hết, để đoạn tuần tự phía sau trúng cache


def _nuot_loi(fn):
    try:
        fn()
    except Exception as e:
        print(f"[song_song] nạp trước lỗi (bỏ qua, sẽ gọi lại tuần tự): {e}")
