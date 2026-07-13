# MinIO Bucket Replication — backup A → B

Nhân bản dữ liệu data lake sang một MinIO thứ 2 (backup/DR) **một chiều**, tự động,
không sửa code Spark/Flink. Mỗi object ghi vào MinIO nguồn được MinIO tự đẩy sang MinIO đích.

## Sơ đồ

```
Ingest → Kafka → Flink/Spark ─ghi─> MinIO A (nguồn)
                                        │  MinIO tự async replicate mỗi object mới (+ xóa)
                                        ▼
                                     MinIO B (đích / backup)
```

## Endpoint

| Vai trò | Endpoint (S3 API) | Creds | Ghi chú |
|---------|-------------------|-------|---------|
| **A — nguồn** | `http://192.168.100.60:9000` | `minio` / `minio123` | MinIO của stack kafka-flink (khớp `.env`) |
| **B — đích** | `http://192.168.100.66:9001` | `admin` / `12345678` | Máy khác. **Cổng S3 API là 9001** (9000 trên máy này là Hadoop IPC, KHÔNG phải MinIO). Có sẵn bucket khác — không đụng. |

Bucket được replicate: `warehouse` (Olist) + `hdos-warehouse` (HDOS).

## Đây là config runtime, KHÔNG phải code

Replication **không nằm trong repo**. Nó là cấu hình lưu **bên trong bản thân MinIO A**
(`.minio.sys/` trong volume `minio_data`). Được thiết lập bằng cách gửi lệnh `mc` trực tiếp
qua HTTP tới MinIO đang chạy — **không cần SSH, không cần push/deploy**.

- ✅ Đã chạy live, không cần đẩy gì lên server.
- ✅ Sống qua restart container (config trong volume).
- ⚠️ Nếu `docker compose down -v` (xóa volume) thì mất theo → phải chạy lại các lệnh dưới.

Muốn config **tự dựng lại khi deploy mới từ số 0**: nhúng các lệnh `mc` (bước 1–3) vào
service `minio-init` trong `docker-compose.yaml`.

## Điều kiện bắt buộc

1. Có MinIO thứ 2 (đích).
2. Bucket **cùng tên** tồn tại ở cả 2 bên.
3. **Versioning bật ở cả 2 bên** — MinIO chỉ replicate được khi bucket có versioning.
4. Mạng từ A → B thông (A là bên chủ động đẩy).

## Các bước đã thực hiện

`mc` chạy qua Docker (không cần cài trên máy), `--network host` để tới được LAN:

```bash
MC="docker run --rm --network host --entrypoint mc -v $HOME/.mc-replication:/root/.mc minio/mc:latest"

# alias
$MC alias set A http://192.168.100.60:9000 minio minio123
$MC alias set B http://192.168.100.66:9001 admin 12345678

# 1) versioning 2 bên (bắt buộc) + tạo bucket ở B
for b in warehouse hdos-warehouse; do
  $MC version enable A/$b
  $MC mb --ignore-existing B/$b
  $MC version enable B/$b
done

# 2) rule replication A → B (delete + delete-marker + existing-objects, priority 1)
for b in warehouse hdos-warehouse; do
  $MC replicate add A/$b \
    --remote-bucket http://admin:12345678@192.168.100.66:9001/$b \
    --replicate "delete,delete-marker,existing-objects" \
    --priority 1
done

# 3) backfill dữ liệu ĐÃ CÓ sẵn (existing-objects mới chỉ "cho phép"; resync mới thật sự đẩy)
#    Lấy ARN từ: $MC replicate ls A/<bucket>
$MC replicate resync start A/warehouse      --remote-bucket <ARN-warehouse>
$MC replicate resync start A/hdos-warehouse --remote-bucket <ARN-hdos-warehouse>
```

Ý nghĩa `--replicate`:
- `delete` — xóa version cũng được replicate.
- `delete-marker` — xóa "mềm" (delete marker) cũng replicate → B luôn phản chiếu A.
- `existing-objects` — cho phép replicate cả object đã tồn tại trước khi tạo rule (cần `resync` để chạy thật).

## Kiểm tra / vận hành

```bash
bash ops/minio-replication-status.sh          # object count 2 bên + replicate status

# thủ công:
$MC replicate status A/warehouse              # Replicated / Queued / Errors / Link
$MC replicate resync status A/warehouse --remote-bucket <ARN>
```

Lưu ý về `resync status`: cột **Failed** ở đây gây hiểu nhầm — object nào đã replicate qua
đường live sẽ bị đếm là "không cần reset", không phải lỗi truyền. Nhìn `replicate status`
(Errors / Link) mới là nguồn chính xác.

## Giới hạn & failover

- **Một chiều A → B.** Query/ghi vẫn chỉ vào A; B chỉ là bản sao dự phòng.
- **Không tự failover.** Nếu A chết, phải trỏ tay `MINIO_ENDPOINT` (Iceberg REST + Trino +
  Spark) sang B. Vì bucket **cùng tên** nên đường dẫn `s3://warehouse/...` vẫn khớp.
- **Async.** B trễ hơn A một chút; mất mạng thì object xếp hàng ở A và tự đẩy lại khi nối lại
  (không mất dữ liệu).
- Yêu cầu 2 MinIO **cùng version** (khuyến nghị của MinIO).

## Tài liệu chính thức

- [Enable One-Way Server-Side Bucket Replication (community / AGPLv3)](https://docs.min.io/community/minio-object-store/administration/bucket-replication/enable-server-side-one-way-bucket-replication.html)
- [Bucket Replication — tổng quan](https://docs.min.io/aistor/administration/replication/bucket-replication/)
- [`mc replicate add` reference](https://docs.min.io/enterprise/aistor-object-store/reference/cli/mc-replicate/mc-replicate-add/)
- [Multi-Site (active-active) replication](https://docs.min.io/community/minio-object-store/administration/bucket-replication/enable-server-side-multi-site-bucket-replication.html)
