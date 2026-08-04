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

ĐÃ TRẢI RA 33 SERVICE (03/08/2026). Trước đó chỉ `dashboard/features/kpis` dùng, tức
là 1 trong hơn 140 endpoint — phần còn lại vẫn cộng dồn độ trễ y như cũ.

BA LUẬT khi thêm chỗ dùng mới, rút từ đợt trải này:

1. CHỈ NẠP CÂU SẼ CHẠY. Nhánh `if/else` chọn bảng nào, phân trang nào — thì chỉ nạp
   nhánh được chọn (xem `m07/kpi_detail`, `m03/radiology_orders_detail`). Nạp cả hai
   nhánh là tự tay tăng gấp đôi tải để đổi lấy đúng 0 giây.
2. NẠP ĐÚNG THAM SỐ. Khoá cache là NGUYÊN VĂN câu SQL, nên lệch một tham số là nạp
   một câu khác hẳn: câu thật vẫn phải chạy, còn câu vừa nạp thì không ai dùng. Chỗ
   nào bộ tham số dài thì gom ra một biến rồi dùng chung cho cả hai lượt — xem
   `dashboard/features/visits`. Dùng `functools.partial` thay lambda khi chỉ là bó
   sẵn tham số, đọc rõ hơn và không dính bẫy late-binding của lambda trong vòng lặp.
3. CÓ PHỤ THUỘC THÌ CHIA ĐỢT, ĐỪNG BỎ CUỘC. `m06/revenue_kpis` phải biết ngày báo
   cáo rồi mới hỏi được doanh thu của ngày đó: xếp thành 2 đợt song song (3 câu +
   3 câu) vẫn hơn hẳn 6 câu nối đuôi. Còn nơi nào chỉ có đúng 2 câu mà câu sau cần
   kết quả câu trước (`m06/revenue_hourly`, `m01/max_waiting_by_day`) thì KHÔNG dùng
   hàm này — không có gì để song song, thêm vào chỉ tổ rối.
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
