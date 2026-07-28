# Seed 50 bệnh nhân LIÊN THÔNG 4 màn hình (M01–M04)

Ngày dữ liệu: **2026-07-28**. Sinh bởi `seed_connected_50.py`, kiểm bởi `check_connected_50.py`.

---

## 1. Vì sao làm lại bộ seed này

Bộ seed cũ sinh dữ liệu **riêng cho từng màn hình**. Kết quả trên dữ liệu thật đang nằm ở
`hdos-raw-seed`:

| Bảng | Bệnh nhân | Ngày |
|---|---|---|
| `fact_kham_chua_benh` | BN032 | 2026-07-27 |
| `fact_ket_qua_xn` | BN040 | 2026-07-27 |
| `fact_dieu_tri` | BN047 | 2026-07-19 |
| `fact_phau_thuat` | BN003 | **2026-04-29** |

Bốn màn hình, bốn bệnh nhân khác nhau, ca mổ lệch ba tháng. Hệ quả:

- Không thể lần theo một bệnh nhân từ **khám → xét nghiệm → nhập viện → phẫu thuật**. Đây chính
  là mục đích của trung tâm điều hành.
- **Không có bất biến nào để đối chiếu** ⇒ không có cách nào biết dữ liệu đúng hay sai. "Khó biết
  dữ liệu có đúng không" không phải là thiếu test, mà là hệ quả cấu trúc: mỗi bảng là một thế giới riêng.
- Có bản ghi mâu thuẫn nội tại: một lượt khám mang `trang_thai_xn_id = 6` ("đã trả kết quả")
  trong khi **toàn bộ mốc thời gian xét nghiệm đều NULL**.

Bộ seed này chỉ có **một tập bệnh nhân duy nhất** sinh ra mọi bảng fact. Bệnh nhân hiển thị
"chờ CLS" ở M01 thì **chắc chắn** có dòng trong `fact_ket_qua_xn`; bệnh nhân nằm giường ở M02 thì
**chắc chắn** có lượt khám ở M01 đã cho nhập viện; ca mổ ở M04 **chắc chắn** thuộc về một bệnh
nhân đang có giường ở M02.

---

## 2. Cách chạy

```bash
cd dan_work
python3 seed_connected_50.py --out seed_out_connected     # sinh 31 bảng
python3 check_connected_50.py seed_out_connected          # kiểm 27 bất biến
```

Không cần thư viện ngoài, chỉ cần Python 3. Script **tất định** (seed cố định): chạy lại cho ra
file giống hệt, nên có thể sinh lại bất cứ lúc nào thay vì phải lưu dữ liệu.

Kết quả mong đợi của bước kiểm:

```
ALL INVARIANTS HOLD
  patients=50  visits=50  labs=52  imaging=12  inpatients=18  surgeries=8
```

Định dạng output — **giống hệt raw hiện tại**:

```
seed_out_connected/<table>/ingest_date=2026-07-28/<table>_<ts>_<batch>.json
```

JSONL, mỗi dòng một bản ghi, có đủ `_ingested_at` / `_batch_id` / `_source`.

---

## 3. Đẩy dữ liệu lên

Đường ghi duy nhất là API ingest (đúng nguyên tắc "một đường ghi, không phân kỳ"):

```
POST /api/v1/ingest/<table>
```

31 bảng, mỗi bảng một lần gọi, đọc từng dòng trong file JSONL tương ứng. Sau khi đẩy xong,
DAG `hdos_dm` (`@continuous`) sẽ tự nạp vào bronze → silver → `_latest` ở lần chạy kế tiếp.

### Quy trình đầy đủ (28/07/2026)

Hai script trong `hdos-serving/tools/`, cố ý TÁCH RỜI — xoá là việc dùng lại được cho
mọi nguồn, còn nạp thì gắn với định dạng của từng bộ sinh:

```bash
# 1. sinh + tự kiểm 27 bất biến
cd dan_work
python3 seed_connected_50.py --out seed_out_connected
python3 check_connected_50.py seed_out_connected

# 2. XOÁ — silver (Trino) + NDJSON mock trong raw zone (MinIO .66)
docker exec hdos-serving python tools/data_wipe.py --dry-run   # xem trước
docker exec hdos-serving python tools/data_wipe.py

# 3. NẠP
docker cp dan_work/seed_out_connected hdos-serving:/tmp/danwork_out
docker exec -e INGEST_API_KEY=... hdos-serving \
    python tools/danwork_load.py --in /tmp/danwork_out --base-url http://localhost:8000
```

`data_wipe.py` chỉ đụng prefix `hdos-raw-seed/`; `hdos-raw/` (dữ liệu thật bên thứ ba
bắn sang) không công cụ nào của ta được xoá. Bộ sinh khai `_source = "seed_connected_50"`,
tên này phải có trong `storage.SEED_SOURCES` thì lô mới vào đúng prefix mock —
`danwork_load.py` kiểm lúc khởi động và từ chối chạy nếu lệch.

**HAI BẢNG BỘ SINH CHƯA LÀM** — `dim_vat_tu` và `dim_trang_thai_phong_mo`. Sau khi wipe
chúng rỗng, và vì M04 LEFT JOIN vào chúng nên bảng vật tư vẫn có dòng nhưng cột tên
trống. Tạm nạp từ CSV cũ:

```bash
docker exec -e INGEST_API_KEY=... hdos-serving python tools/seed_reset.py \
    --skip-wipe --no-shift --only dim_vat_tu --only dim_trang_thai_phong_mo \
    --base-url http://localhost:8000
```

Khoá của hai bảng này khớp đúng thứ fact của bộ sinh tham chiếu (VT001/2/3/9, DVT01–03),
nhưng nên đưa hẳn vào `seed_connected_50.py` để bỏ nốt phụ thuộc CSV.

### Cảnh báo: không có bước tịnh tiến thời gian

`DAY = date(2026, 7, 28)` là hằng số cứng và giờ trong ngày cũng cố định. Bộ CSV cũ có
bước dịch mốc neo về "lúc chạy" (`seed_reset.py`), bộ này thì không. Hai hệ quả:

* **Trong ngày** — các KPI đo bằng `localtimestamp − mốc` cứ tăng dần. "Chờ khám TB" của
  M01 ghi 34 phút ở mục 5 chỉ đúng tại thời điểm sinh; nạp lúc 09:40 thì đo ra 109 phút.
  Truy vấn KHÔNG sai — kiểm lại từ chính JSONL cho ra đúng con số API trả về.
* **Sang ngày hôm sau** — M01 lọc `date(time_dang_ky_kham) = current_date` nên toàn bộ
  KPI về 0. M03/M04 thì vẫn chạy vì chúng neo theo ngày mới nhất có dữ liệu.

Nghĩa là phải sinh + nạp lại mỗi ngày, hoặc thêm bước tịnh tiến vào bộ sinh.

**Lưu ý về ngày:** repository của m03 và m04 neo theo **NGÀY MỚI NHẤT CÓ DỮ LIỆU**, không phải
`current_date` (đúng như comment trong `m03/common/repository.py`). Vì vậy toàn bộ hoạt động
trong ngày phải nằm trên **một ngày duy nhất** — nếu trộn nhiều ngày thì màn hình chỉ hiển thị
lát cắt mới nhất. Bệnh nhân nội trú vẫn được cho nhập viện từ trước để ALOS và BOR không bị suy biến.

---

## 4. Cấu trúc 50 bản ghi

Mỗi bệnh nhân có **đúng một lượt khám M01** — đó là 50 bản ghi. Các màn hình sâu hơn chỉ chứa
những bệnh nhân mà hành trình thực sự đi tới đó:

| Nhóm | Số BN | Xuất hiện ở |
|---|---|---|
| Ngoại trú đã xong | 12 | M01 |
| Ngoại trú đang xử lý | 8 | M01 (4 ca chưa được gọi vào khám) |
| Có xét nghiệm | 8 | M01 + M03 |
| Có chẩn đoán hình ảnh | 4 | M01 + M03 |
| Cấp cứu → nhập viện | 10 | M01 + M02 + M03 |
| Nhập viện → phẫu thuật | 8 | M01 + M02 + M03 + M04 |

**Trạng thái được SUY RA, không gán tự do.** Đây là điểm khác biệt cốt lõi:

- `trang_thai_kham_id` suy từ việc mốc thời gian nào đã có.
- `trang_thai_xn_id` suy từ **chính các dòng `fact_ket_qua_xn` của bệnh nhân đó**.
- `tat_phut` = `t_tra_kq − t_lay_mau`, tính ra chứ không phải số điền tay.
- `so_ngay_dt` tính từ ngày nhập viện và ngày ra viện.

Nhờ vậy không thể tái diễn lỗi "khai báo đã trả kết quả nhưng không có xét nghiệm nào".

### Ví dụ lần theo một bệnh nhân qua cả 4 màn hình

```
BN043 — Đặng Quang Dũng
  M01  SK20260728-0043   khoa PB003, đăng ký 12:11, đã khám xong, nhập viện = true
  M03  2 chỉ định XN: XN_PT, XN_CAY          (cùng BN043)
  M02  lượt 900011, giường G017, khoa PB005, vào viện 26/07, LOS 2.12 ngày
  M04  PT20260728-001  Kết hợp xương đùi, phòng OR_02, 13:26 → 15:28
```

Bấm vào tên bệnh nhân ở bất kỳ màn hình nào, ba màn hình còn lại đều có bệnh nhân đó với trạng
thái nhất quán.

---

## 5. Số liệu mong đợi trên FE

Nếu số trên giao diện lệch so với bảng dưới thì **lỗi nằm ở câu truy vấn, không phải ở dữ liệu**.

| Màn hình | Số liệu |
|---|---|
| **M01** | Tổng lượt khám **50** · cấp cứu **10** (2 chưa phân công) · chờ khám TB **34 phút** · chờ tối đa **55 phút** · dòng chảy: chờ khám 4 / đang khám 14 / chờ CLS 6 / hoàn thành 32 · theo phòng: PB003=22, PB002=18, PB001=10 |
| **M02** | BOR **42.1%** (16/38 giường) · nội trú đang điều trị **16** · nguy kịch **1** · ALOS **3.74 ngày** · theo khoa: PB004 6/14, PB005 4/16, PB006 6/8 |
| **M03** | **52** chỉ định XN · đang xử lý **11** · TAT: HH 59p / SH 54p / VS 58p · critical **3** · CĐHA: CT 5, MRI 3, XQ 4 · chờ đọc **4** · PACS **74.1%** |
| **M04** | Ca mổ **8** · đang mổ **1** · tai biến **2** · tử vong **0** · 6 phòng mổ · thời gian mổ TB **83 phút** |

Bộ dữ liệu được điều chỉnh để **mọi widget đều có số khác 0**. Bản sinh đầu tiên cho ra 0 ca CT,
0 bệnh nhân chờ khám và 0 tai biến — khi đó không phân biệt được "số 0 đúng" với "truy vấn hỏng".

---

## 6. Hai điểm lệch tên khoá — GIỮ NGUYÊN, KHÔNG SỬA

Hai khoá dưới đây lệch tên giữa fact và dim. Repository đang chạy đã xử lý đúng rồi
(xem comment trong `m03/common/repository.py` và `m04/common/repository.py`), nên seed **giữ
nguyên tên cũ**; sửa ở đây sẽ làm hỏng truy vấn đang chạy:

| Fact | Dim |
|---|---|
| `fact_ket_qua_xn.ma_xn` | `dim_xet_nghiem.**ma_dv_xn**` |
| `fact_phau_thuat.ma_dich_vu` | `dim_dich_vu.**ma_dv_phau_thuat**` |

Ngoài ra `fact_cdha` dùng cột thật là **`ma_modality`**, không phải `ma_nhom_dv_cdha` như SQL
trong file spec Excel — spec sai ở chỗ này, dữ liệu đúng.

Ba điểm trên nên được thống nhất lại trong hợp đồng dữ liệu, nhưng là việc riêng, không nên gộp
vào lần seed này.

---

## 7. Các dim đã được bổ sung cho đủ

Bộ seed cũ có mấy dim quá mỏng khiến màn hình không thể render:

| Dim | Cũ | Nay | Hệ quả của bản cũ |
|---|---|---|---|
| `dim_trang_thai_dt` | 1 dòng (id 0) | 3 (0/1/2) | `fact_dieu_tri.trang_thai = 1` trỏ vào khoá không tồn tại |
| `dim_nhom_xn` | 2 nhóm | 3 (HH/SH/VS) | Card "Vi sinh" ở M03 không bao giờ hiện được |
| `dim_trang_thai_xn` | 5 | 6 | Thiếu trạng thái theo mô tả trong sheet Mart |
| `dim_tt_thanh_toan` | 2 | 3 | Thiếu "Đã thanh toán" |
| `dim_trang_thai_kham` | 2 | 3 | Thiếu "Đã khám xong" |

---

## 8. 27 bất biến được kiểm tự động

`check_connected_50.py` kiểm và in rõ dòng nào sai. Nhóm chính:

- **Toàn vẹn tham chiếu** — mọi khoá ngoại đều trỏ tới một dòng dim có thật (kể cả hai khoá lệch tên ở mục 6).
- **Thứ tự mốc thời gian** — 10 mốc của M01 không giảm; không có mốc nào có mặt khi mốc bắt buộc trước đó còn NULL.
- **Trạng thái khớp mốc thời gian** — `trang_thai_kham_id = 3` ⟺ có `time_hoan_thanh`; `"Đã có y lệnh"` ⟺ có `time_ra_ylenh`; `is_ca_cap_cuu` ⇒ khoa là Cấp cứu.
- **Liên thông M01 ↔ M03** — lượt khám khai có trạng thái xét nghiệm ⇒ bệnh nhân đó có dòng trong `fact_ket_qua_xn`; `trang_thai_xn_id = 6` (không chỉ định XN) ⇒ bệnh nhân đó **không** có dòng XN nào.
- **Chuỗi nhập viện M02** — mọi bệnh nhân nội trú đều có lượt khám M01 với `trang_thai_nhap_vien = true`; đã ra viện ⟺ có `time_ra_vien`; `is_nguy_kich` ⇒ `trang_thai = 2`.
- **Giường M02** — tập giường "đang dùng" trong snapshot **trùng khớp** tập giường có sự kiện nằm chưa đóng; không giường nào có hai bệnh nhân cùng lúc.
- **Chuỗi phẫu thuật M04** — mọi ca mổ thuộc về một bệnh nhân đang nội trú; giờ mổ ≥ giờ nhập viện; ca đã kết thúc thì giờ kết thúc > giờ bắt đầu; tai biến/tử vong luôn có giá trị (`0 = Không`, **đếm `<> 0`, không phải `IS NOT NULL`**); `ngay_key` khớp `time_bat_dau_phau_thuat`.

Không ca mổ nào vắt qua nửa đêm — bản sinh đầu có một ca 22:41 → 00:39, đẩy `time_ket_thuc` sang
ngày hôm sau trong khi `ngay_key` vẫn ở ngày cũ, đúng cái bẫy đã ghi trong
`m04/common/repository.py`. Đã kẹp toàn bộ ca mổ vào trong ngày làm việc.
