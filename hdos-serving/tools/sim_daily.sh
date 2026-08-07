#!/bin/sh
# ─────────────────────────────────────────────────────────────────────────────
# sim_daily.sh — bọc `tools/simulator.py` để nó chạy NGÀY QUA NGÀY, không cần ai
# bật tay. Đây là lệnh khởi động của container `hdos-sim` (xem docker-compose).
#
# ╔═══════════════════════════════════════════════════════════════════════════╗
# ║ VÌ SAO PHẢI DỰNG LẠI TIẾN TRÌNH MỖI NỬA ĐÊM — KHÔNG PHẢI `while True` ĐỜI ║
# ║ ĐỜI CỦA SIMULATOR                                                         ║
# ╚═══════════════════════════════════════════════════════════════════════════╝
# `simulator.py` chốt NGÀY CHẠY ngay lúc import:
#
#     REAL_TODAY  = date.today()                    (dòng ~306)
#     SHIFT_DAYS  = REAL_TODAY - ANCHOR             → `_shift_key()`
#
# `SHIFT_DAYS` tịnh tiến mọi khoá ngày đọc từ `seed/*.csv` về hôm nay. Nó KHÔNG
# được tính lại trong vòng lặp, nên một tiến trình sống qua nửa đêm sẽ mang cái
# dịch của NGÀY HÔM QUA sang ngày mới, và hai bảng tra theo khoá ngày hụt ngay:
#
#   · `TON_THEO_NGAY` (M07) — `_tick_m07` in "bộ seed không có lát cắt tồn kho
#     cho ngày YYYYMMDD, bỏ qua" rồi thôi. Kho đứng hình từ ngày thứ hai.
#   · `SNAP_KEY` (M02, giường × ngày) — `_snapshot()` tra hụt và lặng lẽ `return`.
#
# Cho tiến trình chết lúc 00:00 rồi dựng lại thì `date.today()` chạy lại, hai
# bảng tra khớp ngày mới, và ngày nào cũng như ngày đầu. Đó là toàn bộ ý đồ của
# file này.
#
# MẤT GÌ KHI DỰNG LẠI: trạng thái trong bộ nhớ (`_visits`, `_xn`, `_ors`…) — vài
# chục việc đang dở của lúc giao ngày. Riêng phần quan trọng nhất, giường đang có
# người và lượt nội trú đang mở, được `_nap_trang_thai_dang_mo()` ĐỌC LẠI TỪ
# TRINO ở mỗi lần khởi động, nên không có chuyện gán trùng giường hay lượt nội
# trú không bao giờ ra viện (xem docstring của hàm đó). Cần `SIM_TRINO_HOST` trỏ
# đúng, thiếu là nó lùi về đọc seed CSV và bắt đầu gán chồng.
#
# ── BÙ NHỊP ĐẦU NGÀY (`--burst`) ────────────────────────────────────────────
# Bật container lúc 15h thì từ 06:00 tới giờ chưa có nhịp nào — dashboard trống
# trơn nửa ngày. Nên lần chạy ĐẦU TIÊN của mỗi ngày dồn bù đúng số nhịp của quãng
# đã trôi qua (`--burst`, đồng hồ chạy từ 06:00 tới bây giờ nên TAT/thời gian chờ
# vẫn ra số thật, xem docstring `_burst`).
#
# Mốc "đã bù cho ngày nào" ghi ở $STATE — CỐ Ý để trong lớp ghi của container,
# KHÔNG dựng volume: stack này không có volume nào (`docker compose down -v` phải
# vô hại). Hệ quả đúng như mong muốn:
#   · container restart / máy reboot  → lớp ghi còn → KHÔNG bù lại → không thổi
#     phồng số liệu của ngày đang chạy.
#   · `up -d --build` dựng container mới → mất mốc → bù lại một lượt. Chấp nhận
#     được vì đó là thao tác có người bấm, và nhịp bù chỉ cộng thêm việc chứ
#     không đè lên dữ liệu cũ (mỗi lần chạy có dải khoá riêng, xem `_RUN_BLOCK`).
#
# ── ĐÓNG SỔ NGÀY HÔM QUA (`--close-day`) ────────────────────────────────────
# Tiến trình bị cắt lúc 00:00 khi trong tay còn việc dở, nên nếu không làm gì thì
# NGÀY HÔM QUA vĩnh viễn có lượt "đang chờ khám", phiếu XN "chưa trả kết quả", ca
# "đang mổ" — trạng thái bất khả thi ở một ngày đã đóng sổ, và nó cộng thẳng vào
# các KPI tồn đọng. Mỗi lần đổi ngày, script gọi `--close-day <hôm qua>`: hàm đó
# đọc đúng những dòng dở dang CỦA SIMULATOR từ kho (qua Trino) rồi POST lại bản
# đã hoàn tất. Nội trú cố ý không đụng — nằm viện vắt qua đêm là chuyện thường.
#
# ── CHỈNH ─────────────────────────────────────────────────────────────────────
#   SIM_INTERVAL_SECONDS  giây mỗi nhịp (mặc định 30)
#   SIM_BURST_FROM_HOUR   giờ mở cửa để tính nhịp bù (mặc định 6)
#   SIM_BURST_MAX         trần nhịp bù, chặn cú dội API lúc bật muộn (mặc định 400)
#                         Đo trên .60 ngày 07/08/2026: 358 nhịp mất 52 phút, tức
#                         ~8,7 giây/nhịp — mỗi nhịp POST vài lô và ingest ghi
#                         thẳng Iceberg trên .66, lại chen với người đang mở
#                         dashboard (serving chạm 95% CPU suốt lúc bù). 400 nhịp
#                         vì thế ≈ 1 tiếng. Đừng nâng lên hàng nghìn: bật container
#                         lúc chiều muộn là nhịp bù chạy vắt qua nửa đêm.
#   Mọi biến SIM_* khác đi thẳng xuống simulator.py.
#
# ⚠️ GIỜ VIỆT NAM. Container đặt TZ=Asia/Ho_Chi_Minh; `date` ở đây và `_now()`
# trong simulator phải cùng múi, không thì "nửa đêm" của script lệch 7 tiếng so
# với ngày mà dữ liệu đóng dấu.
# ─────────────────────────────────────────────────────────────────────────────
set -u

: "${SIM_INTERVAL_SECONDS:=30}"
: "${SIM_BURST_FROM_HOUR:=6}"
: "${SIM_BURST_MAX:=400}"

STATE=/tmp/hdos-sim-da-bu
cd /srv/hdos || exit 1

echo "[sim_daily] khởi động · API=${SIM_API_BASE:-?} · trino=${SIM_TRINO_HOST:-?}" \
     "· nhịp ${SIM_INTERVAL_SECONDS}s · giờ máy $(date '+%F %T %Z')"

while :; do
    ngay=$(date +%F)
    gio=$(date +%-H)
    phut=$(date +%-M)

    # ── Giao ngày: đóng sổ hôm qua, rồi bù nhịp cho hôm nay ──
    # $STATE giữ NGÀY CHẠY GẦN NHẤT, nên khác hôm nay nghĩa là vừa qua nửa đêm
    # (hoặc container mới dựng). Hai việc dưới đây chỉ chạy đúng một lần mỗi ngày.
    truoc=$(cat "$STATE" 2>/dev/null || true)
    if [ "$truoc" != "$ngay" ]; then
        # Tiến trình của hôm qua bị cắt lúc 00:00 giữa lúc còn việc dở, nên ngày
        # đó nằm lại với lượt "đang chờ khám", phiếu XN "chưa trả kết quả", ca
        # "đang mổ" — trạng thái không thể tồn tại ở một ngày đã đóng sổ, mà lại
        # bơm thẳng vào các KPI tồn đọng. `--close-day` đọc đúng những dòng đó TỪ
        # KHO (chỉ dòng của simulator) rồi POST lại bản đã hoàn tất. Nội trú cố ý
        # không đụng: nằm viện vắt qua đêm là chuyện thường.
        if [ -n "$truoc" ]; then
            echo "[sim_daily] đóng sổ ngày $truoc"
            python3 tools/simulator.py --close-day "$truoc" \
                || echo "[sim_daily] [!] đóng sổ $truoc lỗi rc=$? — bỏ qua, chạy tiếp ngày mới"
        fi
        if [ "$gio" -ge "$SIM_BURST_FROM_HOUR" ]; then
            nhip=$(( ((gio - SIM_BURST_FROM_HOUR) * 60 + phut) * 60 / SIM_INTERVAL_SECONDS ))
            [ "$nhip" -gt "$SIM_BURST_MAX" ] && nhip=$SIM_BURST_MAX
            if [ "$nhip" -gt 0 ]; then
                echo "[sim_daily] $ngay: bù $nhip nhịp cho quãng ${SIM_BURST_FROM_HOUR}:00 → $(date +%H:%M)"
                python3 tools/simulator.py --burst "$nhip" \
                    || echo "[sim_daily] [!] burst kết thúc với rc=$? — vẫn chạy tiếp vòng lặp"
            fi
        fi
        echo "$ngay" > "$STATE"
    fi

    # ── Vòng lặp realtime, hẹn giờ chết đúng nửa đêm ──
    # Đếm giây tới 00:00 TẠI ĐÂY, không phải ở đầu vòng: đóng sổ + bù nhịp ở trên
    # ngốn hàng chục phút, tính trước là hẹn giờ trễ đúng bấy nhiêu và tiến trình
    # sống lấn sang ngày mới với `date.today()` cũ. Cộng 5s đệm để nó chắc chắn
    # chết SAU mốc giao ngày — chết ngay trước thì lần sau vẫn ra ngày cũ và vòng
    # lặp quay tại chỗ.
    con_lai=$(( (23 - $(date +%-H)) * 3600 + (59 - $(date +%-M)) * 60 + (60 - $(date +%-S)) + 5 ))
    echo "[sim_daily] $ngay: vòng lặp realtime, còn ${con_lai}s tới nửa đêm"
    # -s INT để simulator nhận đúng KeyboardInterrupt mà nó vốn bắt và thoát gọn,
    # thay vì bị SIGTERM cắt ngang giữa một lượt POST.
    timeout -s INT "$con_lai" python3 tools/simulator.py
    rc=$?
    echo "[sim_daily] tiến trình dừng lúc $(date '+%F %T') (rc=$rc)"

    # 124 = timeout đã cắt · 130/0 = simulator tự thoát khi nhận INT. Cả ba là
    # đường ĐÚNG (giao ngày). Mã khác nghĩa là nó chết sớm — nghỉ 10s rồi dựng
    # lại, đủ để không quay vòng nóng khi API hoặc Trino đang tắt.
    case "$rc" in
        0|124|130) : ;;
        *) echo "[sim_daily] [!] thoát bất thường, chờ 10s rồi chạy lại"; sleep 10 ;;
    esac
done
