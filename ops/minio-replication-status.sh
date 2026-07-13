#!/usr/bin/env bash
# Kiểm tra trạng thái replication MinIO A (.60:9000) -> B (.66:9001).
# Chạy: bash ops/minio-replication-status.sh
# Yêu cầu: docker (dùng image minio/mc, không cần cài mc trên máy).
set -euo pipefail

MCCFG="${MCCFG:-$HOME/.mc-replication}"
mkdir -p "$MCCFG"

# ── Cấu hình endpoint / credentials ──────────────────────────────────────────
A_EP="http://192.168.100.60:9000"; A_AK="minio"; A_SK="minio123"      # nguồn
B_EP="http://192.168.100.66:9001"; B_AK="admin"; B_SK="12345678"      # đích
BUCKETS="warehouse hdos-warehouse"

mc() { docker run --rm --network host --entrypoint mc -v "$MCCFG:/root/.mc" minio/mc:latest "$@"; }

mc alias set A "$A_EP" "$A_AK" "$A_SK" >/dev/null
mc alias set B "$B_EP" "$B_AK" "$B_SK" >/dev/null

for b in $BUCKETS; do
  echo "══════════ $b ══════════"
  a=$(mc ls --recursive "A/$b" 2>/dev/null | wc -l)
  n=$(mc ls --recursive "B/$b" 2>/dev/null | wc -l)
  echo "Object:  A=$a  B=$n"
  echo "--- replicate status ---"
  mc replicate status "A/$b" 2>&1 | grep -iE "Replicated|Queued|Errors|Link" || true
  echo
done
