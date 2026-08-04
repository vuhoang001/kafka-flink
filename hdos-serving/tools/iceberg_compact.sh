#!/bin/sh
# GỘP FILE + DỌN SNAPSHOT cho mọi bảng silver. Chạy định kỳ bằng cron trên .60.
#
# ╔════════════════════════════════════════════════════════════════════════════╗
# ║ VÌ SAO CẦN                                                                 ║
# ╚════════════════════════════════════════════════════════════════════════════╝
# Mỗi lô ingest ghi MỘT file Parquet mới. Luồng của hệ này là nhiều lô nhỏ liên
# tục (simulator, CDC, seed), nên số file phình theo thời gian trong khi dung
# lượng gần như đứng yên — bảng "vỡ vụn".
#
# Đo trên .60 ngày 03/08/2026, TRƯỚC lần gộp đầu tiên:
#     fact_kham_chua_benh   392 file / 3,6 MB   (trung bình 9,2 KB/file)
#     fact_vat_tu_phau_thuat 133 file
#     fact_ton_kho_snapshot  106 file
# Trino phải mở gần 400 object qua MinIO cho MỘT câu truy vấn: `elapsedTime` trung
# vị 571ms, p90 1.640ms, đỉnh 3.130ms — trong khi `totalCpuTime` chỉ 300–600ms.
# Chênh lệch đó KHÔNG phải tính toán, mà là chi phí mở file.
#
# Gộp xong đo lại cùng endpoint: `dashboard/visits` 2,25s → 1,14s;
# `m01/patients-in-exam` 1,99s → 0,76s. Nhanh 2–3 lần. 3,6 MB gộp lại còn <50 KB —
# gần như toàn bộ dung lượng cũ là footer/schema lặp của 392 file Parquet tí hon.
#
# ⚠️ ĐÂY LÀ VIỆC PHẢI LẶP LẠI, KHÔNG PHẢI SỬA MỘT LẦN. Ngừng chạy thì vài ngày sau
# vụn y như cũ và hệ thống chậm dần lại — đúng triệu chứng "dạo này gọi API rất lâu".
#
# ╔════════════════════════════════════════════════════════════════════════════╗
# ║ AN TOÀN                                                                    ║
# ╚════════════════════════════════════════════════════════════════════════════╝
# `optimize`         chỉ VIẾT LẠI dữ liệu thành ít file to hơn — không đổi dòng nào.
# `expire_snapshots` MỚI là thứ xoá: bỏ snapshot cũ hơn `RETENTION`, tức mất khả
#                    năng time-travel về trước mốc đó. Giữ 7 ngày để còn đường lùi.
#
# Chỉ đụng schema `hdos_silver.hdos_silver` của HDOS. Máy .60 chạy container của
# nhiều dự án khác — script này KHÔNG gọi `docker prune`, không đụng schema khác.
#
#     sh tools/iceberg_compact.sh              # gộp thật
#     sh tools/iceberg_compact.sh --dry-run    # chỉ in số file, không đụng gì
set -u

SCHEMA="${HDOS_SILVER_SCHEMA:-hdos_silver.hdos_silver}"
CATALOG="${SCHEMA%%.*}"
TRINO_CT="${TRINO_CONTAINER:-trino}"
RETENTION="${ICEBERG_SNAPSHOT_RETENTION:-7d}"
# Dưới ngưỡng này thì gộp cũng không đáng — tránh viết lại bảng mỗi đêm vô ích.
NGUONG="${ICEBERG_MIN_FILES:-4}"

DRY=0
[ "${1:-}" = "--dry-run" ] && DRY=1

sql() { docker exec "$TRINO_CT" trino --execute "$1" 2>/dev/null | tr -d '"'; }

echo "[$(date '+%F %T %Z')] gộp file schema $SCHEMA (ngưỡng >$NGUONG file, giữ snapshot $RETENTION)"

BANG=$(sql "SELECT table_name FROM ${CATALOG}.information_schema.tables
            WHERE table_schema = '${SCHEMA#*.}'")
if [ -z "$BANG" ]; then
  echo "  !! không liệt kê được bảng nào — Trino chưa sẵn sàng?" >&2
  exit 1
fi

tong_truoc=0; tong_sau=0; da_gop=0
for b in $BANG; do
  n=$(sql "SELECT count(*) FROM ${SCHEMA}.\"${b}\$files\"")
  # Bảng vừa tạo chưa có snapshot nào thì truy vấn $files lỗi → bỏ qua, không dừng.
  case "$n" in ''|*[!0-9]*) continue;; esac
  tong_truoc=$((tong_truoc + n))
  if [ "$n" -le "$NGUONG" ]; then
    tong_sau=$((tong_sau + n))
    continue
  fi
  if [ "$DRY" = 1 ]; then
    printf '  [dry-run] %-34s %4s file\n' "$b" "$n"
    tong_sau=$((tong_sau + n))
    continue
  fi
  sql "ALTER TABLE ${SCHEMA}.${b} EXECUTE optimize" > /dev/null
  sql "ALTER TABLE ${SCHEMA}.${b} EXECUTE expire_snapshots(retention_threshold => '${RETENTION}')" > /dev/null
  m=$(sql "SELECT count(*) FROM ${SCHEMA}.\"${b}\$files\"")
  case "$m" in ''|*[!0-9]*) m="$n";; esac
  printf '  %-34s %4s → %s file\n' "$b" "$n" "$m"
  tong_sau=$((tong_sau + m))
  da_gop=$((da_gop + 1))
done

echo "[$(date '+%F %T %Z')] xong: $da_gop bảng đã gộp · tổng file $tong_truoc → $tong_sau"
