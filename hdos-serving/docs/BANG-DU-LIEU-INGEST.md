# Từ điển dữ liệu ingest — trường của từng bảng, payload & lệnh curl

Mô tả **mỗi dim/fact có trường gì** (kiểu, bắt buộc/nullable, ý nghĩa) và **lệnh
curl mẫu** để `POST /api/v1/ingest/<table>` vào server `192.168.100.60:8000`.
Cách ingest chung (endpoint, quy tắc, Excel, thêm bảng…) xem
[`HUONG-DAN-INGEST.md`](./HUONG-DAN-INGEST.md).

**Ký hiệu:**
- **Bắt buộc** = phải có key, KHÔNG null (thiếu ⇒ 422).
- **Tùy chọn / nullable** = gửi `null` được (nên gửi key với `null` cho rõ). "Tùy
  chọn (silver)" = cột silver lưu nếu gửi, không gửi thì NULL.
- Thời gian: chuỗi **ISO-8601** `"YYYY-MM-DDTHH:MM:SS"`. Boolean: `true/false`
  (chấp cả `1/0`, `"Yes"/"No"`).

**Chung cho mọi lệnh:** server `http://192.168.100.60:8000`, header
`-H 'Content-Type: application/json'`. Nếu server bật khoá ghi, thêm
`-H 'X-API-Key: <key>'`. Gán biến cho gọn:
```bash
BASE=http://192.168.100.60:8000
```

---

# A. KHÁM CHỮA BỆNH (7 bảng)

## A1. `dim_phong_ban` — Phòng ban / khoa
**PK (upsert):** `ma_phong_ban`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_phong_ban` | chuỗi | ✅ | Mã phòng ban (PK) |
| `ten_phong_ban` | chuỗi | ✅ | Tên phòng ban |
| `loai_phong_ban` | chuỗi | tùy chọn | lam_sang / can_lam_sang / hau_can… |
| `so_giuong` | int | tùy chọn | Số giường của khoa |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_phong_ban \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_phong_ban":"PB01","ten_phong_ban":"Khoa Nội tổng hợp","loai_phong_ban":"lam_sang","so_giuong":30}]}'
```

## A2. `dim_benh_nhan` — Bệnh nhân
**PK:** `ma_benh_nhan`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_benh_nhan` | chuỗi | ✅ | Mã bệnh nhân (PK) |
| `ten_benh_nhan` | chuỗi | ✅ | Họ tên |
| `gioi_tinh` | chuỗi | tùy chọn | Nam / Nữ |
| `ngay_sinh` | date `YYYY-MM-DD` | tùy chọn | Ngày sinh |
| `dia_chi` | chuỗi | tùy chọn | Địa chỉ |
| `so_dien_thoai` | chuỗi | tùy chọn | SĐT |
| `so_bhyt` | chuỗi | tùy chọn | Số thẻ BHYT (có thể null) |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_benh_nhan \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_benh_nhan":"BN001","ten_benh_nhan":"Nguyễn Văn An","gioi_tinh":"Nam","ngay_sinh":"1990-05-12","dia_chi":"Hà Nội","so_dien_thoai":"0912345678","so_bhyt":"DN4790112345678"}]}'
```

## A3. `dim_nhan_vien` — Nhân viên / bác sĩ
**PK:** `ma_nhan_vien`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_nhan_vien` | chuỗi | ✅ | Mã nhân viên (PK) |
| `ten_nhan_vien` | chuỗi | ✅ | Họ tên |
| `vai_tro` | chuỗi | ✅ | Bác sĩ / Điều dưỡng / KTV… |
| `khoa` | chuỗi | tùy chọn | Khoa công tác |
| `gioi_tinh` | chuỗi | tùy chọn | Nam / Nữ |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_nhan_vien \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_nhan_vien":"NV001","ten_nhan_vien":"Nguyễn Thành Long","vai_tro":"Bác sĩ","khoa":"Khoa Nội","gioi_tinh":"Nam"}]}'
```

## A4. `dim_trang_thai_xn` — Trạng thái xét nghiệm (danh mục đóng)
**PK:** `trang_thai_xn_id`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `trang_thai_xn_id` | int | ✅ | Id trạng thái (PK) |
| `trang_thai_xn_desc` | chuỗi | ✅ | Chờ XN / Đã lấy mẫu / Đang XN / Đã trả KQ / Đã duyệt KQ |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_trang_thai_xn \
  -H 'Content-Type: application/json' \
  -d '{"rows":[
    {"trang_thai_xn_id":1,"trang_thai_xn_desc":"Chờ xét nghiệm"},
    {"trang_thai_xn_id":2,"trang_thai_xn_desc":"Đã lấy mẫu"},
    {"trang_thai_xn_id":3,"trang_thai_xn_desc":"Đang xét nghiệm"},
    {"trang_thai_xn_id":4,"trang_thai_xn_desc":"Đã trả kết quả"},
    {"trang_thai_xn_id":5,"trang_thai_xn_desc":"Đã duyệt KQ"}
  ]}'
```

## A5. `dim_tt_thanh_toan` — Trạng thái thanh toán (danh mục đóng)
**PK:** `ma_tt_thanh_toan`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_tt_thanh_toan` | int | ✅ | Mã trạng thái (PK) |
| `ma_thanh_toan_decs` | chuỗi | ✅ | Chưa tạm ứng / Đã tạm ứng / Đã thanh toán (tên cột giữ theo spec) |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_tt_thanh_toan \
  -H 'Content-Type: application/json' \
  -d '{"rows":[
    {"ma_tt_thanh_toan":1,"ma_thanh_toan_decs":"Chưa tạm ứng"},
    {"ma_tt_thanh_toan":2,"ma_thanh_toan_decs":"Đã tạm ứng"},
    {"ma_tt_thanh_toan":3,"ma_thanh_toan_decs":"Đã thanh toán"}
  ]}'
```

## A6. `dim_trang_thai_kham` — Trạng thái khám (danh mục đóng)
**PK:** `trang_thai_kham_id`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `trang_thai_kham_id` | int | ✅ | Id trạng thái (PK) |
| `trang_thai_kham_desc` | chuỗi | ✅ | 1 Đang chờ · 2 Đang khám · 3 Đã khám |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_trang_thai_kham \
  -H 'Content-Type: application/json' \
  -d '{"rows":[
    {"trang_thai_kham_id":1,"trang_thai_kham_desc":"Đang chờ"},
    {"trang_thai_kham_id":2,"trang_thai_kham_desc":"Đang khám"},
    {"trang_thai_kham_id":3,"trang_thai_kham_desc":"Đã khám"}
  ]}'
```

## A7. `fact_kham_chua_benh` — Lượt khám (GRAIN = 1 sổ khám)
**PK:** `so_kham_benh_id`

| Trường | Kiểu | Bắt buộc | Ý nghĩa / FK |
|---|---|---|---|
| `so_kham_benh_id` | chuỗi | ✅ | Mã sổ khám (PK) |
| `benh_nhan_ma` | chuỗi | ✅ | → `dim_benh_nhan.ma_benh_nhan` |
| `benh_nhan_ten` | chuỗi | ✅ | Tên BN (phi chuẩn hoá, khớp dim) |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` |
| `ma_nhan_vien` | chuỗi | nullable | → `dim_nhan_vien` (bác sĩ khám) |
| `trang_thai_kham_id` | int | nullable | → `dim_trang_thai_kham` |
| `trang_thai_xn_id` | int | nullable | → `dim_trang_thai_xn` (null nếu không chỉ định CLS) |
| `ma_tt_thanh_toan` | int | nullable | → `dim_tt_thanh_toan` |
| `trang_thai_ylenh_thuoc` | chuỗi | nullable | Trạng thái y lệnh thuốc (số thì ép sang chuỗi) |
| `is_ca_cap_cuu` | bool | ✅ | Ca cấp cứu? |
| `is_phan_cong_KCB` | bool | ✅ | Đã phân công KCB? (giữ hoa `KCB` theo spec) |
| `trang_thai_nhap_vien` | bool | tuỳ chọn | Lượt khám có dẫn tới nhập viện nội trú? (Yes/No) |
| `time_dang_ky_kham` | datetime | ✅ | Mốc đăng ký (luôn có) |
| `time_bat_dau_kham` | datetime | nullable | Bắt đầu khám |
| `time_chi_dinh_cls` | datetime | nullable | Chỉ định CLS |
| `time_lay_mau` | datetime | nullable | Lấy mẫu |
| `time_chay_may_xn` | datetime | nullable | Chạy máy XN |
| `time_tra_ket_qua_xn` | datetime | nullable | Trả kết quả XN |
| `time_ra_ylenh` | datetime | nullable | Ra y lệnh |
| `time_thanh_toan` | datetime | nullable | Thanh toán |
| `time_xuat_thuoc` | datetime | nullable | Xuất thuốc |
| `time_hoan_thanh` | datetime | nullable | Hoàn thành |

> 10 cột `time_*` **phải có mặt key** (được phép null): mọi KPI M01 = HIỆU giữa
> hai mốc, ví dụ `chờ khám = time_bat_dau_kham − time_dang_ky_kham`.
>
> `trang_thai_nhap_vien` là cột **thêm sau**, nên đang để tuỳ chọn (thiếu key ⇒
> NULL, không reject) để payload cũ không gãy. Khi bên gửi đã bắn ổn định thì
> siết lại thành bắt buộc-có-key trong `ingest/schemas.py`. Các dòng ingest TRƯỚC
> khi có cột này sẽ mang NULL vĩnh viễn — raw của chúng cũng không chứa trường đó
> nên replay lại cũng không dựng ra được giá trị.

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/fact_kham_chua_benh \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{
    "so_kham_benh_id":"SKB0001","benh_nhan_ma":"BN005","benh_nhan_ten":"Hoàng Minh Đức",
    "ma_nhan_vien":"NV001","ma_phong_ban":"PB06","trang_thai_kham_id":1,
    "trang_thai_xn_id":null,"ma_tt_thanh_toan":2,"trang_thai_ylenh_thuoc":null,
    "is_ca_cap_cuu":false,"is_phan_cong_KCB":false,
    "time_dang_ky_kham":"2026-07-16T10:36:03","time_bat_dau_kham":null,
    "time_chi_dinh_cls":null,"time_lay_mau":null,"time_chay_may_xn":null,
    "time_tra_ket_qua_xn":null,"time_ra_ylenh":null,"time_thanh_toan":null,
    "time_xuat_thuoc":null,"time_hoan_thanh":null
  }]}'
```

---

# B. NỘI TRÚ & GIƯỜNG BỆNH (7 bảng)

## B1. `dim_giuong_benh` — Giường bệnh
**PK:** `ma_giuong_benh`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_giuong_benh` | chuỗi | ✅ | Mã giường (PK), vd G05 |
| `ma_buong` | chuỗi | ✅ | Mã buồng, vd P201 |
| `loai_giuong` | chuỗi | ✅ | Thường / Dịch vụ / Hồi sức |
| `is_su_dung` | bool | tuỳ chọn | Giường đang có người nằm? (`1` Yes · `0` No) |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_giuong_benh \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_giuong_benh":"G05","ma_buong":"P201","loai_giuong":"Hồi sức","is_su_dung":1}]}'
```

> `is_su_dung` là cột **thêm sau**, đang để tuỳ chọn (thiếu key ⇒ NULL, không
> reject) để payload cũ không gãy — giống `trang_thai_nhap_vien` của
> `fact_kham_chua_benh`. Khi bên gửi bắn ổn định thì siết lại thành bắt-buộc-có-key
> trong `ingest/schemas.py`.
>
> Đây là trạng thái **tức thời** của danh mục giường. Muốn biết giường bị chiếm
> **ngày nào** thì dùng `fact_giuong_hang_ngay_snapshot.da_su_dung_flag` (B7),
> đừng suy từ cột này.

## B2. `dim_date` — Chiều ngày
**PK:** `ngay_key`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ngay_key` | int | ✅ | Khoá ngày `YYYYMMDD` (PK), vd 20260721 |
| `ngay_day_du` | date | ✅ | `YYYY-MM-DD` |
| `ngay` / `thang` / `quy` / `nam` | int | ✅ | Ngày / tháng / quý / năm |
| `thu_trong_tuan` | chuỗi | ✅ | vd "Thứ Ba" |
| `is_cuoi_tuan` | bool | ✅ | Cờ cuối tuần |
| `is_ngay_le` | bool | ✅ | Cờ ngày lễ |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_date \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ngay_key":20260721,"ngay_day_du":"2026-07-21","ngay":21,"thang":7,"quy":3,"nam":2026,"thu_trong_tuan":"Thứ Ba","is_cuoi_tuan":false,"is_ngay_le":false}]}'
```

## B3. `dim_loai_su_kien_giuong` — Loại sự kiện giường
**PK:** `loai_su_kien_giuong_id`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `loai_su_kien_giuong_id` | int | ✅ | Id (PK) |
| `ten_loai_su_kien_giuong` | chuỗi | ✅ | Gán giường / Đổi giường / Giải phóng |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_loai_su_kien_giuong \
  -H 'Content-Type: application/json' \
  -d '{"rows":[
    {"loai_su_kien_giuong_id":1,"ten_loai_su_kien_giuong":"Gán giường"},
    {"loai_su_kien_giuong_id":2,"ten_loai_su_kien_giuong":"Đổi giường"},
    {"loai_su_kien_giuong_id":3,"ten_loai_su_kien_giuong":"Giải phóng"}
  ]}'
```

## B4. `dim_trang_thai_dt` — Trạng thái điều trị
**PK:** `trang_thai_dt_id`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `trang_thai_dt_id` | int | ✅ | Id (PK): `0` Xuất viện · `1` Đang điều trị |
| `ten_trang_thai_dt` | chuỗi | ✅ | Mô tả trạng thái |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_trang_thai_dt \
  -H 'Content-Type: application/json' \
  -d '{"rows":[
    {"trang_thai_dt_id":0,"ten_trang_thai_dt":"Xuất viện"},
    {"trang_thai_dt_id":1,"ten_trang_thai_dt":"Đang điều trị"}
  ]}'
```

> **Nguy kịch KHÔNG phải trạng thái điều trị** mà là cờ riêng `fact_dieu_tri.is_nguy_kich`
> (bool). Ca đã ra viện (`time_ra_vien` khác NULL) → Xuất viện (0), `is_nguy_kich=false`;
> ca còn nằm (`time_ra_vien` NULL) → Đang điều trị (1), `is_nguy_kich` true/false.

## B5. `fact_dieu_tri` — Lượt điều trị (GRAIN = 1 lần nằm viện)
**PK:** `luot_dieu_tri_id`

| Trường | Kiểu | Bắt buộc | Ý nghĩa / FK |
|---|---|---|---|
| `luot_dieu_tri_id` | bigint | ✅ | Mã lần nằm viện (PK) |
| `ma_benh_nhan` | chuỗi | ✅ | → `dim_benh_nhan` |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` |
| `ma_bac_si_dt` | chuỗi | ✅ | → `dim_nhan_vien` (bác sĩ điều trị) |
| `ma_giuong_benh` | chuỗi | ✅ | → `dim_giuong_benh` (giường hiện tại) |
| `time_nhap_vien_dt` | datetime | ✅ | Nhập viện điều trị |
| `trang_thai` | int | ✅ | → `dim_trang_thai_dt.trang_thai_dt_id` (0 Xuất viện · 1 Đang ĐT) |
| `time_ra_vien` | datetime | nullable | Null nếu đang điều trị |
| `so_ngay_dt` | số thực | nullable | Số ngày điều trị |
| `is_nguy_kich` | bool | tuỳ chọn | Cờ ca nguy kịch (chỉ khi còn nằm; đã ra viện = false) |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/fact_dieu_tri \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"luot_dieu_tri_id":900001,"ma_benh_nhan":"BN005","ma_phong_ban":"PB02","ma_bac_si_dt":"NV001","ma_giuong_benh":"G05","time_nhap_vien_dt":"2026-07-15T09:30:00","trang_thai":1,"time_ra_vien":null,"so_ngay_dt":null,"is_nguy_kich":true}]}'
```

## B6. `fact_giuong_thay_doi` — Sự kiện giường (GRAIN = 1 gán/đổi/giải phóng)
**PK:** `thay_doi_giuong_id`

| Trường | Kiểu | Bắt buộc | Ý nghĩa / FK |
|---|---|---|---|
| `thay_doi_giuong_id` | bigint | ✅ | Mã sự kiện (PK) |
| `luot_dieu_tri_id` | bigint | ✅ | → `fact_dieu_tri` |
| `ma_benh_nhan` | chuỗi | ✅ | → `dim_benh_nhan` |
| `loai_su_kien_giuong_id` | int | ✅ | → `dim_loai_su_kien_giuong` |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` |
| `ma_giuong_benh` | chuỗi | ✅ | → `dim_giuong_benh` |
| `time_bat_dau_nam` | datetime | ✅ | Bắt đầu nằm giường |
| `time_ket_thuc_nam` | datetime | nullable | Null nếu đang nằm |
| `so_ngay_dt` | số thực | nullable | Số ngày-giường của lượt nằm |
| `reason` | chuỗi | nullable | Lý do đổi/giải phóng |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/fact_giuong_thay_doi \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"thay_doi_giuong_id":770001,"luot_dieu_tri_id":900001,"ma_benh_nhan":"BN005","loai_su_kien_giuong_id":2,"ma_phong_ban":"PB02","ma_giuong_benh":"G05","time_bat_dau_nam":"2026-07-15T09:30:00","time_ket_thuc_nam":"2026-07-18T08:00:00","so_ngay_dt":2.94,"reason":"Chuyển khoa Hồi sức"}]}'
```

## B7. `fact_giuong_hang_ngay_snapshot` — Ảnh chụp giường/ngày (GRAIN = 1 giường × 1 ngày)
**PK:** `snapshot_key`

| Trường | Kiểu | Bắt buộc | Ý nghĩa / FK |
|---|---|---|---|
| `snapshot_key` | bigint | ✅ | Khoá dòng ảnh chụp (PK) |
| `ngay_key` | int | ✅ | → `dim_date` (`YYYYMMDD`) |
| `ma_giuong_benh_key` | chuỗi | ✅ | → `dim_giuong_benh` |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` (khoa vật lý của giường) |
| `da_su_dung_flag` | bool | ✅ | Giường có người nằm trong ngày? |
| `ma_benh_nhan_key` | chuỗi | nullable | Null nếu giường trống |
| `luot_dieu_tri_id` | bigint | nullable | Null nếu giường trống |
| `so_gio_su_dung` | số thực | ✅ | Số giờ giường bị chiếm trong ngày (0–24) |

```bash
curl -X POST http://192.168.100.60:8000/api/v1/ingest/fact_giuong_hang_ngay_snapshot \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"snapshot_key":5500123,"ngay_key":20260716,"ma_giuong_benh_key":"G05","ma_phong_ban":"PB02","da_su_dung_flag":true,"ma_benh_nhan_key":"BN005","luot_dieu_tri_id":900001,"so_gio_su_dung":24.0}]}'
```

---

# Ingest cả bộ

- **Thứ tự:** gửi **dim trước, fact sau** (khoá ngoại). Khám chữa bệnh: 6 dim →
  `fact_kham_chua_benh`; nội trú: 4 dim → `fact_dieu_tri` → `fact_giuong_thay_doi`
  → `fact_giuong_hang_ngay_snapshot`.
- **Nhiều dòng:** để nhiều object trong mảng `rows` (tối đa 50.000/lô).
- **Xem danh mục + trường bắt buộc realtime:**
  ```bash
  curl -s http://192.168.100.60:8000/api/v1/ingest/tables | jq .
  ```
- **Ingest cả file Excel** (mỗi sheet = 1 bảng, tự sắp thứ tự): xem
  [`HUONG-DAN-INGEST.md` §5](./HUONG-DAN-INGEST.md).
- **Kiểm chứng:** `SELECT count(*) FROM iceberg.hdos_silver.<table>` trên Trino.
