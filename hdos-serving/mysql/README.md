# `mysql/` — NGUỒN MOCK THỨ HAI: một database đóng vai hệ nguồn

Bộ dữ liệu mock trước nay chỉ có **một** nguồn: `seed/*.csv`. Thư mục này thêm
nguồn thứ hai — một **MySQL** giữ đúng bộ đó nhưng dưới dạng database thật: 63
bảng, có kiểu cột, có khoá chính. Dùng khi cần thử/diễn đường **"lấy dữ liệu từ
DATABASE"** thay vì từ file phẳng.

Hai nguồn, **một bộ dữ liệu, một đường ống**. Chỗ khác nhau duy nhất là bước lấy
ô dữ liệu thô; từ đó trở đi (tịnh tiến thời gian → ép kiểu → POST `/api/v1/ingest`)
là chung một nhánh code trong `tools/seed_reset.py`.

```
seed/*.csv  ─┐
             ├─→ seed_reset.py ─→ POST /api/v1/ingest/<bảng> ─→ raw NDJSON + hdos_silver
MySQL       ─┘   (tịnh tiến + ép kiểu, DÙNG CHUNG)
```

## Dùng

```bash
make mysql-up          # dựng container hdos-mysql (schema tự tạo lúc khởi tạo)
make mysql-load        # đổ 63 bảng từ seed/*.csv vào MySQL   (5.250 dòng)
make mysql-check       # CHỨNG MINH MySQL và CSV ra cùng một payload
make mysql-cli         # mở mysql client để soi/sửa tay
make seed-reset-mysql  # xoá raw+silver rồi nạp lại, lần này ĐỌC TỪ MYSQL
```

Kết nối từ ngoài: `localhost:3307`, db `hdos_source`, user `hdos` / `hdos`
(đổi bằng `MYSQL_SOURCE_*` trong `.env`). Cổng 3307 chứ không 3306 vì `.60` là
máy dùng chung, 3306 thường đã có chủ.

Chạy thẳng script không qua `make` cũng được — mặc định nó trỏ `127.0.0.1:3307`:

```bash
.venv/bin/python tools/mysql_load.py --drop      # dựng lại từ đầu
.venv/bin/python tools/seed_reset.py --source mysql --dry-run --skip-wipe
```

## Ba điều cần biết trước khi sửa

**1. Nguồn sự thật về SCHEMA vẫn là `silver.TABLE_SPECS`.** `schema.sql` trong
thư mục này là **file sinh tự động**, không sửa tay. Kiểu cột suy ra từ kiểu
Arrow đã khai bên đó, danh sách cột lấy từ `seed_build.COLUMNS`, khoá chính lấy
từ `key` / `key_parts`. Thêm cột vào `TABLE_SPECS` rồi:

```bash
make mysql-ddl         # sinh lại schema.sql  → commit file đó
make mysql-ddl-check   # schema.sql có còn khớp TABLE_SPECS không
```

Có bảng kiểu thứ hai là có chỗ để lệch — `mysql_source.kiem_dong_bo()` chạy ngay
lúc import và ném lỗi nếu `TABLE_SPECS` với `COLUMNS` nói hai chuyện khác nhau.

**2. Bảng MySQL KHÔNG có khoá suy diễn.** 10 bảng dùng `key_parts` (vd
`fact_ton_kho_snapshot`) mang thêm một khoá thay thế (`id_ton_kho`) do **chính
tầng ingest** dựng từ các phần khoá. Hệ nguồn không biết tới nó nên bảng ở đây
cũng không có; thay vào đó `key_parts` làm PRIMARY KEY ghép. Nhét khoá suy diễn
vào nguồn là mời người ta sửa tay một giá trị mà ingest sẽ tính đè lên.

**3. MySQL giữ NGUYÊN mốc neo 2026-07-27, không tịnh tiến.** Việc dịch mốc về
"hôm nay" là của `seed_reset.py` lúc nạp lên API. Dịch sẵn trong database thì mỗi
lần dựng lại database là dữ liệu mang một mốc khác — hết tái lập được.

## `make mysql-check` — vì sao nó quan trọng

Nó đọc **cả hai** nguồn qua đúng đường ống của `seed_reset` rồi so từng ô của
payload cuối cùng, tức thứ thật sự được POST đi:

```
✓ dim_benh_nhan                             50 dòng khớp
...
63/63 bảng khớp.
```

Không có bước này thì "hai nguồn cùng một bộ dữ liệu" chỉ là lời hứa — đúng bài
học của `seed_check.py` với bộ seed. Chạy nó sau khi sửa CSV hoặc sửa tay trong
MySQL; báo lệch chính là việc của nó, không phải lỗi.

Sửa CSV rồi muốn MySQL theo kịp: `make mysql-load` (dùng `REPLACE`, chạy lại bao
nhiêu lần cũng được). Muốn dựng lại sạch: `--drop`.

## Không có volume — mất là chuyện bình thường

Đúng tinh thần "stack không trạng thái" ghi ở đầu `docker-compose.yaml`: dữ liệu
nằm trong lớp ghi của container, sống qua `restart`/`stop`, **mất khi
`docker compose down`**. Không sao — `make mysql-load` dựng lại nguyên vẹn trong
một lệnh, và thứ được commit vẫn là CSV. Đổi lại, `docker compose down -v` vẫn vô
hại như trước.

## Bẫy đã biết

- **Client `mysql` mặc định latin1.** Gõ `UPDATE ... SET ten='Nguyễn'` trong
  client mà quên `--default-character-set=utf8mb4` thì bảng nhận `Nguyá»…n` —
  hỏng im lặng. Target `make mysql-cli` đã đặt sẵn cờ đó; gõ `docker exec` tay thì
  tự nhớ. (Driver PyMySQL của tool luôn dùng utf8mb4 nên đường nạp không dính.)
- **`STRICT_ALL_TABLES` là cố ý.** Chuỗi quá dài hay sai kiểu sẽ **báo lỗi** chứ
  không cắt bớt. Nguồn này sinh ra để phát hiện lệch schema; cắt bớt im lặng thì
  nó thành nơi giấu lệch.
- **Cột `DOUBLE` đọc ra khác mặt chữ.** CSV ghi `12` thì MySQL đọc ra `12.0`.
  Khác chữ, **giống hệt sau khi ép kiểu canonical** — tức payload POST y nhau, và
  `mysql-check` (so ở tầng payload) vì thế vẫn báo khớp. Đừng đi "sửa" chỗ này.
- **App KHÔNG đọc database này.** Nó chỉ phục vụ các script trong `tools/`.
  `hdos-serving` không có nhánh code nào truy vấn MySQL.

## File

| File | Vai trò |
|---|---|
| `schema.sql` | **Sinh tự động** — 63 `CREATE TABLE`. Mount vào `/docker-entrypoint-initdb.d/` nên container vừa lên là có sẵn bảng rỗng. |
| `../tools/mysql_source.py` | Sinh DDL, kết nối, đọc/ghi. Chỗ duy nhất biết cách quy đổi ô CSV ↔ giá trị MySQL. |
| `../tools/mysql_load.py` | CLI: tạo bảng · nạp · `--check` · `--emit-ddl` · `--check-ddl`. |
| `../tools/seed_reset.py` | `--source mysql` để nạp lên API từ nguồn này. |
