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

# KHO THUỐC & VTYT (M07)

> Nhóm C (cận lâm sàng M03) và D (phẫu thuật M04) chưa được viết trong file này —
> tra bằng `GET /api/v1/ingest/tables` hoặc đọc `app/modules/ingest/schemas.py`.

**Bốn điểm LỆCH so với file spec Dimension gốc** — cố ý, đã chốt:

1. **Bỏ 4 khoá thay thế** (`thuoc_vtyt_key`, `nhom_ABC_id`, `nhom_VEN_id`,
   `kho_id`). Spec ghi chúng "tự tăng", nhưng luồng này upsert theo khoá do BÊN
   GỬI mang sang — không có chỗ nào tự tăng được, và mọi công thức KPI đều join
   bằng `ma_*`. Tầng gold muốn có surrogate thì tự sinh lúc build.
2. **`fact_ton_kho_snapshot` được THÊM `ngay_key`.** Spec không có cột ngày nào,
   trong khi chính KPI của spec đòi "tại ngày chốt mới nhất". Không có nó thì bảng
   chỉ giữ được một lát cắt (lô sau đè lô trước) và hai chiều `dim_date`/`dim_time`
   không có FK nào trỏ tới.
3. **Không thêm `time_key`** — kho chốt 1 lần/ngày; cột luôn một giá trị là cột chết.
4. **Giữ nguyên chữ hoa `ma_nhom_ABC` / `ma_nhom_VEN`** theo spec (y như
   `is_phan_cong_KCB`). ⚠️ Trino trả tên đã **hạ chữ thường**, nên SQL phải viết
   `ma_nhom_abc` **không có nháy kép**; bọc `"ma_nhom_ABC"` mới là thứ làm hỏng câu.

⚠️ **VED hay VEN:** tiêu đề màn hình spec ghi "ABC-VED", nhưng bảng phân nhóm của
chính spec định nghĩa **V|E|N** (N = Non-essential). Dữ liệu theo VEN.

## K1. `dim_phan_nhom_abc` — Phân nhóm ABC (danh mục đóng, 3 mã)

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_nhom_ABC` | chuỗi | ✅ | PK: `A` \| `B` \| `C` |
| `mo_ta_nhom_ABC` | chuỗi | ✅ | Mô tả nhóm (bệnh viện sửa được, không hard-code) |

## K2. `dim_phan_nhom_ven` — Phân nhóm VEN (danh mục đóng, 3 mã)

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_nhom_VEN` | chuỗi | ✅ | PK: `V` \| `E` \| `N` |
| `mo_ta_nhom_VEN` | chuỗi | ✅ | Mô tả nhóm |

## K3. `dim_kho` — Kho vật lý

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_kho` | chuỗi | ✅ | PK, vd `KHO01` |
| `ten_kho` | chuỗi | ✅ | vd "Kho Dược chính" |

## K4. `dim_thuoc_vtyt` — Danh mục thuốc / VTYT / hoá chất (GRAIN = 1 mã SKU)

Khác hẳn `dim_vat_tu` của M04: bên kia chỉ là vật tư **thấy trong ca mổ** (tiêu
hao theo ca, không có tồn/lô/hạn). Hai bảng nối nhau bằng MÃ, không bằng tên.

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_thuoc_vtyt` | chuỗi | ✅ | PK, vd `T0001`, `VT0402` |
| `ten_thuoc_vtyt` | chuỗi | ✅ | Tên thương mại / tên vật tư |
| `ten_hoat_chat` | chuỗi | nullable | Chỉ thuốc mới có; VTYT/hoá chất = null |
| `ma_duong_dung` | chuỗi | nullable | Mã BYT, vd `1.01` |
| `duong_dung` | chuỗi | nullable | Uống / Tiêm tĩnh mạch / … |
| `ham_luong` | chuỗi | nullable | `500mg`, `10mg/ml` |
| `so_dang_ky` | chuỗi | nullable | SĐK lưu hành, vd `VN-12345-20` |
| `don_vi_tinh` | chuỗi | ✅ | **Chuỗi tự do**, KHÔNG FK sang `dim_dvt` (dim đó là danh mục đóng 3 mã của phòng mổ, không phủ nổi đơn vị kho dược) |
| `ma_nhom_byt` | chuỗi | nullable | Nhóm đấu thầu BYT, vd "Nhóm 1" |
| `phan_loai` | chuỗi | ✅ | Thuốc nội trú / VTYT hao phí / Hoá chất |
| `co_dau_thau` | bool | nullable | Spec ghi TINYINT 1/0 → **chuẩn hoá bool**; gửi `1`/`"1"`/`true` đều nhận |
| `so_qd_thau` | chuỗi | nullable | vd `QĐ/SNQN/145` |
| `so_luong_thau` | số thực | nullable | Số lượng trúng thầu |
| `don_gia_thau` | số thực | nullable | Đơn giá trúng thầu (VNĐ) |
| `sl_ton_min` | số thực | nullable | **Ngưỡng cảnh báo**, không phải số đo. null = chưa đặt định mức |
| `ma_nhom_ABC` | chuỗi | nullable | → `dim_phan_nhom_abc`. null = chưa phân loại |
| `ma_nhom_VEN` | chuỗi | nullable | → `dim_phan_nhom_ven`. null = chưa phân loại |

> HIS **không** định nghĩa ABC/VEN — bệnh viện tự phân loại rồi bắn sang. Vì thế
> cả hai đều nullable: mặt hàng chưa phân loại là trạng thái THẬT, không phải lỗi.

## K5. `fact_ton_kho_snapshot` — Tồn kho (GRAIN = 1 mã × 1 LÔ × 1 KHO × 1 NGÀY)

⚠️ **KHOÁ GHÉP** `(ngay_key, ma_kho, ma_thuoc_vtyt, so_lo)` — bảng thứ hai dùng
`key_parts` sau `fact_pacs_storage`. Cột `id_ton_kho` do ingest **tự dựng**, bên
gửi **không cần gửi**. Đủ 4 thành phần vì cùng một lô của cùng một mã có thể nằm
ở hai kho; thiếu `ma_kho` là hai dòng đè nhau, tổng tồn mất một nửa mà không báo.

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ngay_key` | int | ✅ | → `dim_date.ngay_key` (`YYYYMMDD`) — **ngày chốt kho** |
| `ma_thuoc_vtyt` | chuỗi | ✅ | → `dim_thuoc_vtyt` |
| `ma_kho` | chuỗi | ✅ | → `dim_kho` |
| `so_lo` | chuỗi | ✅ | Số lô của nhà sản xuất |
| `han_su_dung` | ngày ISO | nullable | Hạn của **LÔ**, không phải của mã |
| `sl_ton_kho` | số thực | nullable | Tồn của (lô × kho) tại ngày chốt |

**Hai bẫy phải nhớ khi tiêu thụ bảng này:**

- **Tồn của một MÃ là TỔNG các dòng.** `WHERE sl_ton_kho <= 0` để tìm hàng hết kho
  là SAI: mặt hàng còn 900 viên ở lô B vẫn bị đếm hết chỉ vì lô A đã cạn. Phải
  `GROUP BY ma_thuoc_vtyt` rồi mới so ngưỡng.
- **Hạn dùng gắn với LÔ.** "Hạn của một mặt hàng" = hạn sớm nhất trong các lô
  **còn tồn** (FEFO). Bỏ điều kiện `sl_ton_kho > 0` thì màn hình giục xuất gấp một
  lô đã hết từ lâu.

```bash
# dim trước
curl -X POST http://192.168.100.60:8000/api/v1/ingest/dim_kho \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_kho":"KHO01","ten_kho":"Kho Dược chính"}]}'

# fact sau — KHÔNG gửi id_ton_kho
curl -X POST http://192.168.100.60:8000/api/v1/ingest/fact_ton_kho_snapshot \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ngay_key":20260728,"ma_thuoc_vtyt":"T0001","ma_kho":"KHO01",
                "so_lo":"L240701","han_su_dung":"2027-06-30","sl_ton_kho":850.0}]}'
```

---

# CHẤT LƯỢNG & AN TOÀN NGƯỜI BỆNH (M10) — 9 bảng

Ba nghiệp vụ RỜI NHAU, dùng chung một danh mục kỳ. Khác mọi nhóm ở trên, đây không
phải dữ liệu suy ra từ hoạt động khám chữa bệnh mà là **file do phòng nộp theo kỳ**:

| Nghiệp vụ | Ai nộp | Nhịp | Bảng fact |
|---|---|---|---|
| 83 tiêu chí chất lượng BV (QĐ 6858/QĐ-BYT 2016) | phòng QLCL | **QUÝ** | `fact_danh_gia_tieu_chi_chat_luong` |
| Giám sát nhiễm khuẩn bệnh viện (KSNK) | phòng KSNK | **THÁNG** | `fact_giam_sat_nhiem_khuan` |
| Sự cố y khoa / near-miss | người trực báo cáo | **thời điểm** | `fact_su_co_y_khoa` |

**BỐN ĐIỀU PHẢI BIẾT TRƯỚC KHI GỬI:**

1. **Khoá upsert là MÃ NGHIỆP VỤ, không phải `id_*` tự tăng.** Spec khai
   `id_tieu_chi`/`id_ky_danh_gia`/`id_chi_tieu_ksnk`… là surrogate tự tăng; luồng
   này upsert theo khoá do BÊN GỬI mang sang, mà số tự tăng thì nạp hai lần ra hai
   dòng. Cột `id_*` vẫn nhận (để không mất dữ liệu) nhưng **không truy vấn nào join
   bằng nó**.
2. **Hai fact dùng KHOÁ GHÉP — không gửi cột id.** Mẫu file import của phòng QLCL /
   KSNK không có cột id nào, và bắt họ tự cấp id là chắc chắn sai.
3. **`ma_phong_ban = "TOAN_VIEN"`** cho phần chấm ở cấp viện. Chuỗi, KHÔNG phải
   `null` (null trong khoá ghép làm dòng rơi khỏi filter upsert ⇒ nạp lại là nhân
   đôi) và KHÔNG phải `-1` như công thức KPI của spec viết (cột là varchar mã khoa).
4. **`ma_trang_thai_RCA` của fact trỏ `ma_trang_thai` của dim — LỆCH TÊN**, giữ theo
   spec. Join phải viết tay.

## Q1. `dim_loai_su_co` — Mức độ sự cố (danh mục đóng, 4 mã)
**PK:** `ma_loai_su_co`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `id_loai_su_co` | int | tùy chọn | Số tham chiếu bên gửi — KHÔNG phải khoá |
| `ma_loai_su_co` | chuỗi | ✅ | `NC0` \| `NC1` \| `NC2` \| `NC3` (PK) |
| `loai_su_co_decs` | chuỗi | ✅ | Mô tả mức độ (spec ghi "decs" — giữ nguyên) |

`NC0` = near-miss (đã chặn kịp, chưa tới người bệnh); NC1→NC3 nặng dần.

## Q2. `dim_trang_thai_rca` — Trạng thái phân tích nguyên nhân gốc (4 bậc)
**PK:** `ma_trang_thai` — ⚠️ FK bên fact tên `ma_trang_thai_RCA`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_trang_thai` | chuỗi | ✅ | `RCA_DTRA` \| `RCA_PTICH` \| `RCA_KPHUC` \| `RCA_DONG` |
| `mo_ta_trang_thai_RCA` | chuỗi | ✅ | Mô tả trạng thái |
| `la_da_dong` | bool | tùy chọn | `true` = trạng thái CUỐI (đã đóng hồ sơ) |

`la_da_dong` là thứ quyết định ô Deadline hiện `DONE`. Có cột này thì giao diện
khỏi so chuỗi tiếng Việt, và đổi cách diễn đạt mô tả không làm hỏng logic.

## Q3. `dim_phan_tieu_chi_cl` — 5 phần của bộ tiêu chí
**PK:** `ma_phan`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `id_phan_tieu_chi` | int | tùy chọn | Số tham chiếu bên gửi |
| `ma_phan` | chuỗi | ✅ | `A` \| `B` \| `C` \| `D` \| `E` |
| `ten_phan` | chuỗi | ✅ | Tên phần |
| `so_tieu_chi` | int | tùy chọn | 19 · 14 · 35 · 11 · 4 |

## Q4. `dim_tieu_chi_chat_luong` — 83 tiêu chí (GRAIN = 1 tiêu chí)
**PK:** `ma_tieu_chi`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `id_tieu_chi` | int | tùy chọn | Số tham chiếu — cũng là THỨ TỰ CÔNG BỐ, dùng để sắp bảng |
| `ma_tieu_chi` | chuỗi | ✅ | `A1.1` / `C10.2` / `E2.1` (PK) |
| `ten_tieu_chi` | chuỗi | ✅ | Tên tiêu chí |
| `ma_phan` | chuỗi | ✅ | → `dim_phan_tieu_chi_cl` |
| `ma_chuong` | chuỗi | tùy chọn | `A1` / `C10` — cấp giữa phần và tiêu chí |
| `ten_chuong` | chuỗi | tùy chọn | Tên chương |
| `diem_toi_da` | int | tùy chọn | THANG ĐIỂM (5 với bộ 2.0) |
| `phien_ban_bo_tieu_chi` | chuỗi | tùy chọn | `2.0/QĐ6858-2016` |
| `la_tieu_chi_dac_thu` | bool | tùy chọn | `true` = 4 tiêu chí phần E |

⚠️ **Sắp bảng theo `id_tieu_chi`, đừng sắp theo `ma_tieu_chi`.** Mã là chuỗi nên
"C10.1" đứng ngay sau "C1.1" và trước "C2.1" — sai thứ tự của chính văn bản QĐ, và
người đối chiếu với biên bản giấy không tìm thấy dòng mình cần.

## Q5. `dim_ky_danh_gia` — Kỳ đánh giá (dùng chung quý + tháng)
**PK:** `ma_ky` — duy nhất TOÀN BẢNG (`2026-Q2` và `2026-M07` không đụng nhau)

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `id_ky_danh_gia` | int | tùy chọn | Số tham chiếu bên gửi |
| `ma_ky` | chuỗi | ✅ | `2026-Q2` \| `2026-M07` (PK) |
| `ten_ky` | chuỗi | ✅ | "Quý 2/2026" |
| `loai_ky` | chuỗi | ✅ | `THANG` \| `QUY` \| `NUA_NAM` \| `NAM` |
| `nam` | int | ✅ | Năm |
| `so_ky` | int | tùy chọn | Thứ tự TRONG NĂM (quý 1–4, tháng 1–12) |
| `ngay_bat_dau` / `ngay_ket_thuc` | ngày ISO | tùy chọn | Mốc đầu / cuối kỳ |

⚠️ **KHÔNG có cột "kỳ trước".** Spec nhắc `id_ky_truoc` trong công thức KPI, nhưng
kỳ liền trước SUY RA ĐƯỢC từ `(loai_ky, nam, so_ky)` — thêm cột là thêm chỗ để bên
gửi điền sai, mà điền sai thì card so lệch kỳ và không có gì báo. Vì thế `so_ky` là
cột đáng điền: sắp kỳ bằng phép so số, không phải cắt chuỗi `ma_ky`.

## Q6. `dim_chi_tieu_ksnk` — 6 chỉ tiêu giám sát nhiễm khuẩn
**PK:** `ma_chi_tieu_ksnk`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `id_chi_tieu_ksnk` | int | tùy chọn | Số tham chiếu — cũng là thứ tự hiển thị |
| `ma_chi_tieu_ksnk` | chuỗi | ✅ | `CLABSI`\|`CAUTI`\|`VAP`\|`SSI`\|`HAI_CHUNG`\|`VST` |
| `ten_chi_tieu_ksnk` | chuỗi | ✅ | Tên đầy đủ |
| `nhom_chi_tieu` | chuỗi | tùy chọn | `THIET_BI` \| `PHAU_THUAT` \| `TUAN_THU` \| `CHUNG` |
| `ten_tu_so` / `ten_mau_so` | chuỗi | tùy chọn | Ghi rõ để phòng KSNK điền đúng cột |
| `he_so_quy_doi` | int | tùy chọn | `1000` (ngày-thiết bị) \| `100` (lượt) |
| `don_vi_tinh` | chuỗi | tùy chọn | "ca/1000 ngày-thiết bị" |
| `nguong_khuyen_cao_who` | số thực | tùy chọn | Ngưỡng WHO |
| `nguong_noi_bo` | số thực | tùy chọn | Ngưỡng BV — **ưu tiên hơn** ngưỡng WHO |
| `chieu_tot` | chuỗi | tùy chọn | `THAP_TOT` \| `CAO_TOT` |

**BA CỘT QUYẾT ĐỊNH TÍNH ĐÚNG/SAI, đừng bỏ trống:**
- `he_so_quy_doi` — tỷ lệ = tử/mẫu × hệ số. Trộn hai hệ số vào một phép cộng là ra
  một con số không có đơn vị nào cả.
- `chieu_tot` — thiếu là giao diện tô màu NGƯỢC: vệ sinh tay 88% (rất tốt) bị báo
  đỏ vì "vượt ngưỡng 85".
- `nhom_chi_tieu` — HAI Rate tổng hợp chỉ gộp `THIET_BI` + `PHAU_THUAT` **cùng hệ
  số 1000**; gộp cả `TUAN_THU` là cộng 1.842 lượt rửa tay vào tử số nhiễm khuẩn.

## Q7. `fact_su_co_y_khoa` — Sổ sự cố (GRAIN = 1 sự cố / near-miss)
**PK:** `id_su_co` (degenerate, hiện thẳng trên bảng)

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `id_su_co` | chuỗi | ✅ | vd `SC-26-0041` |
| `phan_loai_su_co` | chuỗi | ✅ | `Sự cố` \| `Near-miss` (NC0 → Near-miss) |
| `ma_loai_su_co` | chuỗi | ✅ | → `dim_loai_su_co` |
| `ma_trang_thai_RCA` | chuỗi | nullable | → `dim_trang_thai_rca.ma_trang_thai` (**LỆCH TÊN**) |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` (khoa phát sinh) |
| `mo_ta_su_co` | chuỗi | ✅ | Diễn giải sự cố — **KHÁC** `dim_loai_su_co.loai_su_co_decs` |
| `time_ghi_nhan_su_co` | ISO datetime | nullable | Mốc ghi nhận |
| `time_deadline_xu_ly` | ISO datetime | nullable | HẠN CHÓT hoàn thành RCA |

**KHÔNG có `ma_benh_nhan`, và đó là quyết định nghiệp vụ.** Báo cáo an toàn người
bệnh là kênh phi trừng phạt; gắn định danh bệnh nhân vào thì không ai dám báo cáo
nữa. Đừng "bổ sung cho đầy đủ".

## Q8. `fact_danh_gia_tieu_chi_chat_luong` — Chấm 83 tiêu chí
**PK GHÉP:** `(ma_ky, ma_tieu_chi, ma_phong_ban)` → ingest tự dựng
`id_ket_qua_danh_gia`. **Bên gửi KHÔNG gửi cột id.**

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_ky` | chuỗi | ✅ | → `dim_ky_danh_gia` (`loai_ky = QUY`) |
| `ma_tieu_chi` | chuỗi | ✅ | → `dim_tieu_chi_chat_luong` |
| `ma_phan` | chuỗi | tùy chọn | → `dim_phan_tieu_chi_cl` |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban`, hoặc `TOAN_VIEN` |
| `diem_danh_gia` | số thực | nullable | 1–5; **NULL** = chưa chấm / không áp dụng |
| `co_du_lieu` | bool | tùy chọn | `false` ⇒ **KHÔNG vào mẫu số** điểm trung bình |
| `ban_ghi_hieu_luc` | bool | tùy chọn | `false` = bản ghi đã bị thay thế |
| `nguon_du_lieu` | chuỗi | tùy chọn | `TU_DONG` \| `NHAP_STRUCTURED` \| `KHAO_SAT` |
| `ghi_chu` | chuỗi | tùy chọn | |

**`co_du_lieu` là cột chống lỗi mà chính spec cảnh báo:** bệnh viện không áp dụng 4
tiêu chí phần E mà vẫn chia cho 83 thì điểm trung bình bị kéo xuống sai. Điểm TB
chỉ tính dòng `co_du_lieu = 1` và **mẫu số thật được hiện lên card**, không phải 83.

**`ten_tieu_chi` trong mẫu file import KHÔNG được lưu xuống fact** — nó ở đó cho
người điền nhìn khỏi nhầm; nguồn sự thật là `dim_tieu_chi_chat_luong`. Chép xuống
fact thì sửa tên ở dim là hai bên trôi khác nhau.

## Q9. `fact_giam_sat_nhiem_khuan` — Giám sát KSNK
**PK GHÉP:** `(ma_ky, ma_chi_tieu_ksnk, ma_phong_ban)` → ingest tự dựng `id_giam_sat`.

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_ky` | chuỗi | ✅ | → `dim_ky_danh_gia` (`loai_ky = THANG`) |
| `ma_chi_tieu_ksnk` | chuỗi | ✅ | → `dim_chi_tieu_ksnk` |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban`, hoặc `TOAN_VIEN` |
| `so_ca_nhiem_khuan` | int | ✅ | **TỬ SỐ** (với VST là số lượt tuân thủ) |
| `so_ngay_nguy_co` | int | ✅ | **MẪU SỐ** — device-days / số ca PT / số cơ hội |
| `ty_le` | số thực | tùy chọn | Bên gửi tính — **CHỈ để đối chiếu** |
| `nguong_ap_dung` | số thực | tùy chọn | Trống ⇒ lùi về ngưỡng trong `dim_chi_tieu_ksnk` |
| `dat_nguong` | bool | tùy chọn | Bên gửi tự kết luận; ta tính lại theo `chieu_tot` |
| `diem_danh_gia` | số thực | tùy chọn | Điểm KSNK tự đánh giá (thang 5) |
| `ghi_chu` | chuỗi | tùy chọn | |

⚠️ **BẮT BUỘC có tử số VÀ mẫu số, không nhận mỗi `ty_le`.** Tỷ lệ là số **phi
cộng**: trung bình cộng tỷ lệ của các khoa KHÔNG bằng tỷ lệ toàn viện. Có tử/mẫu
thì gộp lên mức nào cũng tính lại đúng được; chỉ có tỷ lệ thì mọi con số tổng hợp
đều sai một cách không sửa được. Cột `ty_le` vẫn nhận, nhưng chỉ để đối chiếu —
lệch với số ta tự tính nghĩa là hai bên hiểu khác nhau về mẫu số, và thà thấy sớm.

```bash
# 1) danh mục trước — phần trước tiêu chí, kỳ trước fact
curl -X POST $BASE/api/v1/ingest/dim_phan_tieu_chi_cl \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_phan":"A","ten_phan":"PHẦN A. HƯỚNG ĐẾN NGƯỜI BỆNH (19)","so_tieu_chi":19}]}'

curl -X POST $BASE/api/v1/ingest/dim_tieu_chi_chat_luong \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"id_tieu_chi":1,"ma_tieu_chi":"A1.1","ten_tieu_chi":"Người bệnh được chỉ dẫn rõ ràng, đón tiếp và hướng dẫn khoa học, cụ thể",
                "ma_phan":"A","ma_chuong":"A1","diem_toi_da":5,
                "phien_ban_bo_tieu_chi":"2.0/QĐ6858-2016","la_tieu_chi_dac_thu":false}]}'

curl -X POST $BASE/api/v1/ingest/dim_ky_danh_gia \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_ky":"2026-Q2","ten_ky":"Quý 2/2026","loai_ky":"QUY","nam":2026,"so_ky":2,
                "ngay_bat_dau":"2026-04-01","ngay_ket_thuc":"2026-06-30"}]}'

# 2) chấm 83 tiêu chí — KHÔNG gửi id_ket_qua_danh_gia
curl -X POST $BASE/api/v1/ingest/fact_danh_gia_tieu_chi_chat_luong \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_ky":"2026-Q2","ma_tieu_chi":"A1.1","ma_phan":"A","ma_phong_ban":"TOAN_VIEN",
                "diem_danh_gia":4,"co_du_lieu":true,"ban_ghi_hieu_luc":true,
                "nguon_du_lieu":"TU_DONG","ghi_chu":null}]}'

# 3) giám sát nhiễm khuẩn — KHÔNG gửi id_giam_sat, BẮT BUỘC tử + mẫu
curl -X POST $BASE/api/v1/ingest/fact_giam_sat_nhiem_khuan \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_ky":"2026-M06","ma_chi_tieu_ksnk":"CLABSI","ma_phong_ban":"PB001",
                "so_ca_nhiem_khuan":3,"so_ngay_nguy_co":1250,"ty_le":2.4,
                "nguong_ap_dung":1.5,"dat_nguong":false,"diem_danh_gia":3.0,
                "ghi_chu":"Vượt ngưỡng — đã mở đợt giám sát tăng cường"}]}'

# 4) sự cố y khoa
curl -X POST $BASE/api/v1/ingest/fact_su_co_y_khoa \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"id_su_co":"SC-26-0041","phan_loai_su_co":"Sự cố","ma_loai_su_co":"NC2",
                "ma_trang_thai_RCA":"RCA_DTRA","ma_phong_ban":"PB007",
                "mo_ta_su_co":"Kê đơn quá liều paracetamol, người bệnh tăng men gan",
                "time_ghi_nhan_su_co":"2026-07-23T17:45:00",
                "time_deadline_xu_ly":"2026-08-07T17:00:00"}]}'
```

---

# TÀI CHÍNH — DOANH THU · VIỆN PHÍ · HỒ SƠ BHYT (M06) — 9 bảng

Ba nghiệp vụ, một màn hình hai tab. Khác M10 ở chỗ căn bản: chất lượng/ATNB là dữ
liệu phòng ban **nộp theo kỳ**, còn tài chính **suy ra từ hoạt động** — mỗi đồng
doanh thu phải truy ngược được về một lượt khám / xét nghiệm / ca mổ / ngày giường
có thật.

| Nghiệp vụ | Bảng fact | Nhịp |
|---|---|---|
| Doanh thu realtime | `fact_thu_ngan` + `fact_ke_hoach_doanh_thu` | thời điểm thu tiền |
| Chu kỳ doanh thu (RCM) | `fact_ra_soat_ho_so_bhyt` | RPA quét theo mẻ; BHXH trả lời theo tuần |
| Chi phí phát sinh (giá thành) | `fact_chi_dinh_dich_vu` | thời điểm chỉ định |

Dùng lại 5 dim có sẵn: `dim_date`, `dim_time`, `dim_benh_nhan`, `dim_phong_ban`,
`dim_nhan_vien` — không tạo bản sao.

**SÁU ĐIỂM LỆCH SO VỚI FILE SPEC — cố ý, đã cân nhắc:**

1. **Bỏ mọi khoá thay thế tự tăng** (`dich_vu_key`, `ma_benh_ICD10_id`,
   `trang_thai_id`) như đã làm ở M07. Luồng này upsert theo khoá bên gửi mang
   sang; số tự tăng thì nạp lại lần hai ra dòng thứ hai. **Ngoại lệ:**
   `dim_doi_tuong_thanh_toan.doi_tuong_key` giữ kiểu int — bảng đó là danh mục
   ĐÓNG 4 dòng với id cố định và **không có cột mã nào khác**.
2. **Fact mang đúng TÊN KHOÁ CỦA DIM**, không mang tên `*_key` của spec:
   `ma_benh_nhan` / `ma_phong_ban` / `ma_nhan_vien` / `ma_dich_vu`. Hệ thống này
   đã có BA cặp khoá lệch tên (`ma_xn`↔`ma_dv_xn`, `ma_dich_vu`↔`ma_dv_phau_thuat`,
   `ma_trang_thai_RCA`↔`ma_trang_thai`), cặp nào cũng đã có người viết sai join
   một lần. ⚠️ Còn đúng MỘT chỗ giữ tên riêng: `ma_benh_chinh` (trỏ
   `dim_ma_benh_icd10.ma_benh_ICD10`) — ở đó "bệnh chính" là VAI TRÒ, đặt tên
   `ma_benh_ICD10` thì thêm bệnh kèm theo về sau là hết chỗ.
3. **`dot_dieu_tri_key` trên fact đổi thành `luot_dieu_tri_id`.**
   `dim_dot_dieu_tri` là SCD2 nên khoá của nó là khoá PHIÊN BẢN; trỏ fact vào một
   phiên bản thì phiếu thu đóng đinh vào đối tượng thanh toán tại lúc đó. Fact trỏ
   khoá BỀN của đợt (`fact_dieu_tri.luot_dieu_tri_id` — cũng là chỗ nối M06 với
   nội trú M02); phiên bản nào áp dụng thì suy bằng mốc thời gian.
4. **Bốn fact đều được THÊM KHOÁ.** Spec không khai PK cho bảng nào; không có khoá
   thì upsert chỉ còn append và nạp lại một lô là **nhân đôi doanh thu**.
5. **Tên cột lấy theo bảng Fact của spec, không theo phần SQL của spec** (hai chỗ
   đặt hai tên cho cùng một thứ): `so_tien_de_nghi`→`bhxh_de_nghi_tt` ·
   `ngay_xuat_xml`→`time_gui_ho_so` · `ngay_nhan_ket_qua`→`time_BHXH_tra_ket_qua` ·
   `ly_do`→`loi_RPA` + `de_xuat`. Và `time_ra vien` (có dấu cách) → `time_ra_vien`.
6. **`dim_dich_vu_vien_phi`, KHÔNG phải `dim_dich_vu`** như spec đặt. Tên đó đã bị
   chiếm bởi danh mục dịch vụ **phẫu thuật** của M04 (PK `ma_dv_phau_thuat`); nạp
   đè lên nhau là mất danh mục mổ mà không có lỗi nào báo.

## F1. `dim_doi_tuong_thanh_toan` — Đối tượng thanh toán (danh mục đóng, 4 dòng)
**PK:** `doi_tuong_key`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `doi_tuong_key` | int | ✅ | PK: 1..4 (id CỐ ĐỊNH do bên gửi ấn định, không tự tăng) |
| `ten_doi_tuong` | chuỗi | ✅ | BHYT / Viện phí / Dịch vụ / BH tư nhân |
| `nhom` | chuỗi | tùy chọn | Có BH / Không BH — dùng để gộp biểu đồ cơ cấu |

## F2. `dim_dich_vu_vien_phi` — Danh mục dịch vụ THU TIỀN của cả viện
**PK:** `ma_dich_vu`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_dich_vu` | chuỗi | ✅ | Mã nguồn HIS (PK), vd `DV_XN_GLU` |
| `ten_dich_vu` | chuỗi | ✅ | Tên dịch vụ |
| `loai_dich_vu` | chuỗi | ✅ | Khám / CLS / Thuốc / VT / Giường / PTTT |
| `don_gia_chuan` | số thực | tùy chọn | Đơn giá NIÊM YẾT của danh mục |

> `don_gia_chuan` là NGƯỠNG/giá niêm yết, không phải số đo. Giá thật của một lần
> chỉ định nằm ở `fact_chi_dinh_dich_vu.don_gia` (snapshot) — danh mục sửa giá về
> sau thì hoá đơn cũ vẫn phải giữ giá lúc đó.
>
> Mã dịch vụ nhóm **Thuốc / VT dùng LẠI MÃ của danh mục kho M07**
> (`dim_thuoc_vtyt.ma_thuoc_vtyt`), đúng như `dim_vat_tu` của M04 đã làm. Đặt bộ mã
> riêng là cắt đứt khả năng đối chiếu "thuốc bán ra" với "thuốc xuất kho".

## F3. `dim_ma_benh_icd10` — Danh mục ICD-10
**PK:** `ma_benh_ICD10`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_benh_ICD10` | chuỗi | ✅ | PK, vd `J18.9` |
| `ma_benh_ICD10_ten` | chuỗi | ✅ | Tên bệnh (spec đặt tên cột như vậy) |

⚠️ Giữ chữ hoa theo spec, nhưng **Trino trả tên đã hạ chữ thường** — SQL viết
`ma_benh_icd10`, KHÔNG bọc nháy kép (cùng bài học `ma_nhom_ABC` của M07).

## F4. `dim_trang_thai_hs_bhyt` — Trạng thái hồ sơ BHYT (danh mục đóng, 4 mã)
**PK:** `ma_trang_thai_BHYT`

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `ma_trang_thai_BHYT` | chuỗi | ✅ | `CHUA_GUI` \| `DANG_XU_LY` \| `CHAP_NHAN` \| `TU_CHOI` |
| `mo_ta_trang_thai` | chuỗi | ✅ | CHƯA GỬI / ĐANG XỬ LÝ / CHẤP NHẬN / TỪ CHỐI |
| `la_ket_qua_cuoi` | bool | tùy chọn | `true` = BHXH ĐÃ trả kết quả |

`la_ket_qua_cuoi` là cột **thêm** (spec không có), cùng vai trò `la_da_dong` của
M10: nó là **mẫu số** của cả denial rate lẫn days-in-A/R. Không có nó thì hai chỉ
số phải so chuỗi tiếng Việt, và đổi cách diễn đạt mô tả một lần là hỏng cả hai.

## F5. `dim_dot_dieu_tri` — Đợt điều trị theo PHIÊN BẢN (SCD2)
⚠️ **KHOÁ GHÉP** `(luot_dieu_tri_id, hieu_luc_tu)` → ingest tự dựng
`dot_dieu_tri_key`. **Bên gửi KHÔNG gửi cột đó.**

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `luot_dieu_tri_id` | bigint | ✅ | → `fact_dieu_tri` (M02) |
| `benh_nhan_key` | chuỗi | ✅ | → `dim_benh_nhan.ma_benh_nhan` (lệch tên, theo spec) |
| `ngay_vao` | ngày ISO | nullable | Ngày vào viện |
| `doi_tuong_key` | int | nullable | → `dim_doi_tuong_thanh_toan` — cột dùng để JOIN |
| `doi_tuong_hien_hanh` | chuỗi | nullable | Nhãn snapshot theo spec, **không** dùng để join |
| `hieu_luc_tu` | datetime | ✅ | SCD2 |
| `hieu_luc_den` | datetime | nullable | NULL = đang hiệu lực |
| `is_current` | bool | nullable | Đúng MỘT phiên bản `true` cho mỗi đợt |

## F6. `fact_chi_dinh_dich_vu` — Chỉ định dịch vụ (GRAIN = 1 dịch vụ × 1 thời điểm)
**PK:** `id_chi_dinh` (bên gửi mang sang)

| Trường | Kiểu | Bắt buộc | Ý nghĩa / FK |
|---|---|---|---|
| `id_chi_dinh` | chuỗi | ✅ | PK, vd `CD20260727-00001` |
| `date_key` | int | ✅ | → `dim_date.ngay_key` |
| `time_key` | int | nullable | → `dim_time` (HHMM — dim chốt theo GIỜ ⇒ dùng `HH00`) |
| `ma_benh_nhan` | chuỗi | ✅ | → `dim_benh_nhan` |
| `ma_dich_vu` | chuỗi | ✅ | → `dim_dich_vu_vien_phi` |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` (khoa chỉ định) |
| `ma_nhan_vien` | chuỗi | nullable | → `dim_nhan_vien` (người chỉ định) |
| `doi_tuong_key` | int | nullable | → `dim_doi_tuong_thanh_toan` |
| `luot_dieu_tri_id` | bigint | nullable | → `fact_dieu_tri`; NULL = ngoại trú |
| `so_luong` / `don_gia` / `thanh_tien` | số thực | nullable | `thanh_tien = so_luong × don_gia` |
| `trang_thai` | chuỗi | nullable | Đã thu / Chưa thu (degenerate) |

⚠️ **`thanh_tien` Ở ĐÂY LÀ CHI PHÍ PHÁT SINH, KHÔNG PHẢI DOANH THU** — chính spec
ghi "CHƯA phải doanh thu". Cộng bảng này với `fact_thu_ngan` là đếm hai lần cùng
một đồng tiền. **Chênh giữa hai bảng mới là thứ card RPA nói tới.**

## F7. `fact_thu_ngan` — Phiếu thu (GRAIN = 1 DÒNG DỊCH VỤ trên 1 phiếu)
**PK:** `id_thu_ngan`. **NGUỒN DOANH THU DUY NHẤT của HDOS.**

| Trường | Kiểu | Bắt buộc | Ý nghĩa / FK |
|---|---|---|---|
| `id_thu_ngan` | chuỗi | ✅ | PK, vd `TN20260727-00001` |
| `date_key` / `time_key` | int | ✅ / nullable | → `dim_date` / `dim_time` (nguồn biểu đồ theo giờ) |
| `ma_benh_nhan` | chuỗi | ✅ | → `dim_benh_nhan` |
| `ma_dich_vu` | chuỗi | nullable | → `dim_dich_vu_vien_phi`; NULL với phiếu tạm ứng |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` |
| `ma_nhan_vien` | chuỗi | nullable | → `dim_nhan_vien` (người thu) |
| `doi_tuong_key` | int | nullable | → `dim_doi_tuong_thanh_toan` |
| `luot_dieu_tri_id` | bigint | nullable | NULL = ngoại trú |
| `time_vao_vien` / `time_ra_vien` | datetime | nullable | Của ĐỢT, không phải của phiếu |
| `so_phieu` | chuỗi | ✅ | Số phiếu thu (degenerate), vd `PT-2026-04511` |
| `loai_phieu` | chuỗi | ✅ | Thu tiền / Tạm ứng / Hoàn ứng / Miễn giảm |
| `thanh_tien` · `bhyt_tra` · `bn_tra` · `bncct` · `bntt` | số thực | nullable | Xem quan hệ dưới |
| `la_doanh_thu` | **bool** | nullable | Cờ ghi nhận doanh thu |

**HAI ĐIỀU PHẢI NHỚ KHI TIÊU THỤ BẢNG NÀY:**

- **`la_doanh_thu` KIỂU BOOLEAN.** SQL viết `WHERE f.la_doanh_thu`, KHÔNG `= 1` —
  Trino không so boolean với số nguyên, **cả câu hỏng** chứ không phải lệch số.
  Quy tắc: `true` ⟺ (`loai_phieu = 'Thu tiền'` và ngoại trú) HOẶC thuộc phiếu
  quyết toán nội trú. Tạm ứng thuần tuý = `false` — đó là tiền GIỮ HỘ, cộng vào là
  doanh thu phình theo số lần bệnh nhân nạp tiền.
- **Năm cột tiền có quan hệ, đừng cộng bừa:**
  `thanh_tien = bhyt_tra + bn_tra` và `bn_tra = bncct + bntt`. Cộng cả năm là đếm
  phần bệnh nhân **ba lần**.

## F8. `fact_ra_soat_ho_so_bhyt` — Hồ sơ BHYT (accumulating snapshot)
**PK:** `ma_ho_so` (degenerate, hiện thẳng trên bảng)

Khác mọi fact còn lại: một dòng được **CẬP NHẬT dần** qua ba mốc (đối soát nội bộ
→ gửi BHXH → nhận kết quả). Upsert theo `ma_ho_so` chính là thứ làm việc đó chạy
được; đổi sang append là mỗi lần cập nhật thêm một dòng.

| Trường | Kiểu | Bắt buộc | Ý nghĩa / FK |
|---|---|---|---|
| `ma_ho_so` | chuỗi | ✅ | PK, vd `BHYT-26-0841` |
| `ma_benh_nhan` / `ma_phong_ban` | chuỗi | ✅ | → `dim_benh_nhan` / `dim_phong_ban` |
| `ma_benh_chinh` | chuỗi | nullable | → `dim_ma_benh_icd10.ma_benh_ICD10` (**lệch tên có chủ ý**) |
| `doi_tuong_key` | int | nullable | → `dim_doi_tuong_thanh_toan` |
| `ma_nhan_vien` | chuỗi | nullable | → `dim_nhan_vien` (người giám định) |
| `luot_dieu_tri_id` | bigint | nullable | → `fact_dieu_tri` |
| `time_vao_vien` / `time_ra_vien` | datetime | nullable | Của đợt điều trị |
| `tong_chi` | số thực | nullable | Tổng tiền chi của đợt |
| `bhxh_de_nghi_tt` | số thực | nullable | ĐỀ NGHỊ BHXH thanh toán (spec SQL gọi `so_tien_de_nghi`) |
| `bn_tu_tra` | số thực | nullable | Bệnh nhân tự trả + cùng chi trả |
| `kq_ra_soat` | chuỗi | nullable | `OK` \| `Cần sửa` (RPA nội bộ) |
| `so_tien_rui_ro` | số thực | nullable | **Chỉ có giá trị khi `kq_ra_soat <> 'OK'`** |
| `loi_RPA` / `de_xuat` | chuỗi | nullable | Lỗi RPA phát hiện + đề xuất xử lý |
| `time_doi_soat` | datetime | nullable | RPA/kế toán rà soát nội bộ |
| `time_gui_ho_so` | datetime | nullable | Gửi cổng BHXH — **t0 của Days in A/R** |
| `lan_nop_dau` | bool | nullable | `true` = lần nộp đầu (clean claim đếm cột này) |
| `trang_thai_hien_tai` | chuỗi | nullable | → `dim_trang_thai_hs_bhyt.ma_trang_thai_BHYT` |
| `time_BHXH_tra_ket_qua` | datetime | nullable | **t1 của Days in A/R**; NULL khi CHƯA GỬI |

> ⚠️ **`lan_nop_dau` khai theo TÊN CỘT, không theo con số ví dụ của spec.** Spec
> ghi ngược đời "lần nộp đầu → Value: 0"; cột tên là `lan_nop_dau` nên `true` phải
> nghĩa là "đúng, lần đầu".
>
> ⚠️ Cột `loi_RPA` và `time_BHXH_tra_ket_qua` viết hoa theo spec — SQL viết
> `loi_rpa` / `time_bhxh_tra_ket_qua` chữ thường, không nháy kép.

## F9. `fact_ke_hoach_doanh_thu` — Kế hoạch doanh thu (GRAIN = 1 khoa × 1 THÁNG)
⚠️ **KHOÁ GHÉP** `(thang_key, ma_phong_ban)` → ingest tự dựng `id_ke_hoach`.

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `thang_key` | int | ✅ | **YYYYMM** (202607), KHÔNG phải `ngay_key` YYYYMMDD |
| `ma_phong_ban` | chuỗi | ✅ | → `dim_phong_ban` |
| `ke_hoach_doanh_thu` | số thực | nullable | VNĐ |

> ⚠️ **KẾ HOẠCH CHỈ CÓ CẤP THÁNG.** Spec ghi FK "dim_date (cấp tháng)" nhưng
> `dim_date` khoá theo NGÀY nên không có dòng nào để join — muốn nối thì
> `nam * 100 + thang`. Hệ quả: **kế hoạch NGÀY phải suy ra** bằng cách chia đều
> cho số ngày trong tháng (chính spec ghi vậy), nó là XẤP XỈ chứ không phải con số
> Phòng TCKT giao — giao diện phải nói rõ điều đó.

```bash
# 1) danh mục trước — dịch vụ / đối tượng / ICD / trạng thái hồ sơ
curl -X POST $BASE/api/v1/ingest/dim_doi_tuong_thanh_toan \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"doi_tuong_key":1,"ten_doi_tuong":"BHYT","nhom":"Có BH"}]}'

curl -X POST $BASE/api/v1/ingest/dim_dich_vu_vien_phi \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_dich_vu":"DV_XN_GLU","ten_dich_vu":"Glucose máu",
                "loai_dich_vu":"CLS","don_gia_chuan":25000}]}'

curl -X POST $BASE/api/v1/ingest/dim_ma_benh_icd10 \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_benh_ICD10":"J18.9","ma_benh_ICD10_ten":"Viêm phổi, không xác định"}]}'

curl -X POST $BASE/api/v1/ingest/dim_trang_thai_hs_bhyt \
  -H 'Content-Type: application/json' \
  -d '{"rows":[
    {"ma_trang_thai_BHYT":"CHUA_GUI","mo_ta_trang_thai":"CHƯA GỬI","la_ket_qua_cuoi":false},
    {"ma_trang_thai_BHYT":"DANG_XU_LY","mo_ta_trang_thai":"ĐANG XỬ LÝ","la_ket_qua_cuoi":false},
    {"ma_trang_thai_BHYT":"CHAP_NHAN","mo_ta_trang_thai":"CHẤP NHẬN","la_ket_qua_cuoi":true},
    {"ma_trang_thai_BHYT":"TU_CHOI","mo_ta_trang_thai":"TỪ CHỐI","la_ket_qua_cuoi":true}
  ]}'

# 2) SCD2 đợt điều trị — KHÔNG gửi dot_dieu_tri_key
curl -X POST $BASE/api/v1/ingest/dim_dot_dieu_tri \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"luot_dieu_tri_id":900001,"benh_nhan_key":"BN005","ngay_vao":"2026-07-15",
                "doi_tuong_key":1,"doi_tuong_hien_hanh":"BHYT",
                "hieu_luc_tu":"2026-07-15T09:30:00","hieu_luc_den":null,"is_current":true}]}'

# 3) fact — chi phí trước, thu tiền sau
curl -X POST $BASE/api/v1/ingest/fact_chi_dinh_dich_vu \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"id_chi_dinh":"CD20260727-00001","date_key":20260727,"time_key":900,
                "ma_benh_nhan":"BN005","ma_dich_vu":"DV_XN_GLU","ma_phong_ban":"PB007",
                "ma_nhan_vien":"NV001","doi_tuong_key":1,"luot_dieu_tri_id":900001,
                "so_luong":1,"don_gia":25000,"thanh_tien":25000,"trang_thai":"Đã thu"}]}'

curl -X POST $BASE/api/v1/ingest/fact_thu_ngan \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"id_thu_ngan":"TN20260727-00001","date_key":20260727,"time_key":900,
                "ma_benh_nhan":"BN005","ma_dich_vu":"DV_XN_GLU","ma_phong_ban":"PB007",
                "ma_nhan_vien":"NV051","doi_tuong_key":1,"luot_dieu_tri_id":900001,
                "time_vao_vien":"2026-07-15T09:30:00","time_ra_vien":null,
                "so_phieu":"PT-2026-04511","loai_phieu":"Thu tiền","thanh_tien":25000,
                "bhyt_tra":20000,"bn_tra":5000,"bncct":3750,"bntt":1250,
                "la_doanh_thu":true}]}'

curl -X POST $BASE/api/v1/ingest/fact_ra_soat_ho_so_bhyt \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"ma_ho_so":"BHYT-26-0841","ma_benh_nhan":"BN005","ma_phong_ban":"PB007",
                "ma_benh_chinh":"J18.9","doi_tuong_key":1,"ma_nhan_vien":"NV055",
                "luot_dieu_tri_id":900001,"time_vao_vien":"2026-07-15T09:30:00",
                "time_ra_vien":"2026-07-20T10:00:00","tong_chi":33600000,
                "bhxh_de_nghi_tt":33400000,"bn_tu_tra":200000,"kq_ra_soat":"OK",
                "so_tien_rui_ro":null,"loi_RPA":null,"de_xuat":null,
                "time_doi_soat":"2026-07-21T08:30:00","time_gui_ho_so":"2026-07-22T09:00:00",
                "lan_nop_dau":true,"trang_thai_hien_tai":"DANG_XU_LY",
                "time_BHXH_tra_ket_qua":null}]}'

# 4) kế hoạch — KHÔNG gửi id_ke_hoach, thang_key là YYYYMM
curl -X POST $BASE/api/v1/ingest/fact_ke_hoach_doanh_thu \
  -H 'Content-Type: application/json' \
  -d '{"rows":[{"thang_key":202607,"ma_phong_ban":"PB007","ke_hoach_doanh_thu":5000000000}]}'
```

---

# Ingest cả bộ

- **Thứ tự:** gửi **dim trước, fact sau** (khoá ngoại). Khám chữa bệnh: 6 dim →
  `fact_kham_chua_benh`; nội trú: 4 dim → `fact_dieu_tri` → `fact_giuong_thay_doi`
  → `fact_giuong_hang_ngay_snapshot`; kho thuốc: `dim_phan_nhom_abc` +
  `dim_phan_nhom_ven` + `dim_kho` → `dim_thuoc_vtyt` → `fact_ton_kho_snapshot`;
  chất lượng & ATNB: `dim_phan_tieu_chi_cl` → `dim_tieu_chi_chat_luong`, cùng
  `dim_ky_danh_gia` + `dim_chi_tieu_ksnk` + `dim_loai_su_co` + `dim_trang_thai_rca`
  → 3 fact M10; tài chính: `dim_doi_tuong_thanh_toan` + `dim_dich_vu_vien_phi` +
  `dim_ma_benh_icd10` + `dim_trang_thai_hs_bhyt` → `dim_dot_dieu_tri` →
  `fact_chi_dinh_dich_vu` → `fact_thu_ngan` → `fact_ra_soat_ho_so_bhyt` +
  `fact_ke_hoach_doanh_thu`. (M06 còn FK sang `fact_dieu_tri` của M02 qua
  `luot_dieu_tri_id` — nạp nội trú trước thì dữ liệu mới đọc được trọn vẹn.)
- **Nhiều dòng:** để nhiều object trong mảng `rows` (tối đa 50.000/lô).
- **Xem danh mục + trường bắt buộc realtime:**
  ```bash
  curl -s http://192.168.100.60:8000/api/v1/ingest/tables | jq .
  ```
- **Ingest cả file Excel** (mỗi sheet = 1 bảng, tự sắp thứ tự): xem
  [`HUONG-DAN-INGEST.md` §5](./HUONG-DAN-INGEST.md).
- **Kiểm chứng:** `SELECT count(*) FROM iceberg.hdos_silver.<table>` trên Trino.
