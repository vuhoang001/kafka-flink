# `seed-template/` — 33 file CSV rỗng để tự nhập dữ liệu test

Mỗi file chỉ có **dòng header** = đúng tên & đúng thứ tự cột mà luồng ingest chờ
đợi. Nhập dữ liệu vào đây rồi nạp bằng `tools/seed_reset.py` là ra một bộ dữ liệu
test do mình kiểm soát hoàn toàn, thay cho `seed/*.csv` (bộ mock sinh máy).

Sinh lại bộ mẫu này: `python tools/seed_template.py` · kiểm header còn khớp:
`python tools/seed_template.py --check`.

> **KHÔNG ĐƯỢC SỬA DÒNG HEADER.** `seed_reset.py` so header với
> `seed_build.COLUMNS`, lệch một chữ / một dấu gạch dưới / một thứ tự cột là nó
> dừng và không nạp gì. Thêm cột mới thì phải sửa `silver.TABLE_SPECS` +
> `ingest/schemas.py` + `COLUMNS` trước (xem `make contract-check`).

---

## 1. Sáu quy ước phải nắm trước khi gõ ô đầu tiên

| # | Quy ước | Sai thì bị gì |
|---|---|---|
| 1 | **Ô trống = NULL.** Đừng gõ `NULL`, `N/A`, `-`, hay dấu cách. | `"NULL"` là chuỗi 4 ký tự; mọi điều kiện `IS NULL` (ca chưa phân công BS, ca đang mổ, giường đang có người) sai hết. |
| 2 | **Thời điểm = ISO-8601 ĐỦ NGÀY GIỜ**: `2026-07-27T14:05:00`. | Gõ tắt `14:05` hoặc `27/07/2026 14:05` → Silver nuốt lỗi, ghi NULL **im lặng**, không có 422 nào để lần ra. |
| 3 | **Ngày** (`ngay_day_du`, `ngay_sinh`) = `2026-07-27`. **Khoá ngày** (`*_key`, `date_key_*`) = `20260727` (8 chữ số, không gạch). | Excel hay tự đổi `20260727` thành ngày — format cột thành *Text* trước khi gõ. |
| 4 | **Bool viết `true` / `false`** (thường, không hoa). Nhận thêm `1/0`, `yes/no`. | `Có`/`Không` không parse được → 422 cả lô. |
| 5 | **Số thập phân dùng dấu chấm**: `8.35`, không phải `8,35`. | Dấu phẩy làm vỡ cột CSV. |
| 6 | **Lưu UTF-8 KHÔNG BOM**, phân tách bằng dấu phẩy. Ô có dấu phẩy thì bọc `"..."`. | Excel bản cũ lưu kèm BOM → tên cột đầu thành `﻿ma_...` → loader báo lệch header. Dùng LibreOffice / VS Code, hoặc Excel → *Save as CSV UTF-8* rồi kiểm lại bằng `--check`. |

## 2. Chọn cách xử lý thời gian TRƯỚC khi nhập

`seed_reset.py` mặc định **tịnh tiến** toàn bộ mốc thời gian sao cho mốc neo
`2026-07-27 12:00` = lúc chạy. Hai cách dùng, chọn một:

**Cách A — theo mốc neo (khuyên dùng).** Nhập ngày giờ quanh `2026-07-27`, và mọi
việc còn **dở dang** (đang chờ khám, đang mổ, chưa trả KQ) đặt ngay *trước*
`2026-07-27 12:00`. Nạp bằng `make seed-reset` (không cờ) → dữ liệu tự trôi về
"hôm nay", nên các màn hình lọc `current_date` luôn có số, hôm nay hay tháng sau
cũng vậy. "Chờ 42 phút" vẫn đúng 42 phút vì timestamp dịch cả phần giờ.

**Cách B — ngày thật, không dịch.** Nhập ngày giờ thật rồi nạp với `--no-shift`.
Đơn giản hơn, nhưng sang hôm sau mọi widget "hôm nay" trống trơn.

Ba thứ loader tính hộ khi tịnh tiến, không cần lo: mã có nhúng ngày
(`SK20260727-0001`, `PT…`, `MAU…`, `PCD…`, `ACC…`) được vá theo; `ngay_sinh`
**không** bị dịch (tuổi bệnh nhân đứng yên); khoá ngày của CLS/phẫu thuật được
suy lại từ timestamp nên luôn khớp.

## 3. Thứ tự nhập

Nhập **dim trước, fact sau** (fact tham chiếu mã của dim). Trong nhóm dim thì
nhóm trước, dịch vụ sau. Nạp cũng theo đúng thứ tự này, tự động.

```
DANH MỤC NỀN          dim_phong_ban → dim_nhan_vien → dim_benh_nhan → dim_date
KHÁM (M01)            dim_trang_thai_kham · dim_trang_thai_xn · dim_tt_thanh_toan
                      → fact_kham_chua_benh
NỘI TRÚ (M02)         dim_giuong_benh · dim_loai_su_kien_giuong · dim_trang_thai_dt
                      → fact_dieu_tri → fact_giuong_thay_doi
                      → fact_giuong_hang_ngay_snapshot
CẬN LÂM SÀNG (M03)    dim_nhom_xn → dim_xet_nghiem → dim_nguong_critical
                      dim_nhom_dv_cdha → dim_dich_vu_cdha
                      dim_trang_thai_cls · dim_time
                      → fact_ket_qua_xn · fact_cdha · fact_pacs_storage
PHẪU THUẬT (M04)      dim_phong_mo · dim_dich_vu · dim_trang_thai_phong_mo
                      dim_dvt → dim_vat_tu · dim_tai_bien · dim_tu_vong
                      → fact_phau_thuat → fact_vat_tu_phau_thuat
```

**Không bảng nào được thiếu file**, kể cả bảng không dùng tới — loader đọc đủ 33
file. Bảng không cần dữ liệu thì để nguyên file chỉ có header (0 dòng).

## 4. Mười một danh mục nên chép nguyên — mã đã "dính" vào code

Widget lọc thẳng theo các mã dưới đây (`trang_thai_kham_id = 1`, `loai = 'XN'`,
`ma_trang_thai_phong_mo = 3`, đếm tai biến `<> 0`…). Đổi mã = phải sửa code, nên
cứ dán nguyên rồi đổi phần **mô tả** nếu muốn.

`dim_trang_thai_kham.csv`
```csv
1,Đang chờ
2,Đang khám
3,Đã khám xong
```
`dim_trang_thai_xn.csv`
```csv
1,Chờ xét nghiệm
2,Đã lấy mẫu
3,Đang xét nghiệm
4,Đã trả kết quả
5,Đã duyệt KQ
6,Đã đăng ký khám (Không có XN)
```
`dim_tt_thanh_toan.csv`
```csv
1,Chưa tạm ứng
2,Đã tạm ứng
3,Đã thanh toán
```
`dim_trang_thai_dt.csv`
```csv
0,Xuất viện
1,Đang điều trị
```
`dim_loai_su_kien_giuong.csv`
```csv
1,Gán giường
2,Đổi giường
3,Giải phóng giường
```
`dim_trang_thai_cls.csv` — cột `loai` bắt buộc đúng `XN` / `CĐHA`, mã phải duy
nhất trên toàn bảng (khoá chính chỉ một cột):
```csv
TT_XN_CD,Đã chỉ định,XN
TT_XN_LM,Đã lấy mẫu,XN
TT_XN_TH,Đang thực hiện,XN
TT_XN_KQ,Trả kết quả,XN
TT_HA_CD,Đã chỉ định,CĐHA
TT_HA_TH,Đang thực hiện,CĐHA
TT_HA_KQ,Trả kết quả,CĐHA
```
`dim_trang_thai_phong_mo.csv`
```csv
1,Vệ sinh
2,Sẵn sàng
3,Đang mổ
```
`dim_tai_bien.csv` / `dim_tu_vong.csv` — mã `0` = "Không", **mọi ca mổ đều phải
có giá trị** (tỷ lệ tai biến đếm `<> 0`, không phải `IS NOT NULL`):
```csv
0,Không
1,Tai biến do phẫu thuật
2,Tai biến do gây mê
3,Tai biến do thủ thuật
```
```csv
0,Không
1,Tử vong trên bàn mổ
2,Tử vong sau 24 giờ
```
`dim_dvt.csv` — danh mục đóng 3 mã (màn hình hiển thị "Số lượng · đơn vị"):
```csv
DVT01,Cái
DVT02,Bộ
DVT03,Chiếc
```
`dim_nhom_dv_cdha.csv` — mã nhóm cũng chính là `ma_modality` bên dịch vụ/fact:
```csv
MOD_CT,CT
MOD_MRI,MRI
MOD_XQ,X-quang
```

Hai bảng cơ học khác nên chép thẳng từ `seed/`: `dim_time.csv` (24 dòng, mỗi giờ
một dòng, `time_key` = HHMM dạng số) và `dim_date.csv`.
Riêng `dim_date`, nếu nạp bằng `seed_reset.py` thì **chỉ cần điền cột
`ngay_day_du`** — 8 cột còn lại (kể cả `ngay_key`) được loader tính lại từ ngày
đó. Nhập bằng đường khác (`ingest_excel.py`, gọi API trực tiếp) thì phải điền đủ.

---

## 5. Từ điển trường

Cột **Trống?**: `KHOÁ` = khoá chính, không được trống và không được trùng ·
`bắt buộc` = để trống là 422 cả lô · `được trống` = ô trống hợp lệ, thành NULL.

### Danh mục nền

**`dim_phong_ban.csv`** — khoa/phòng. Ví dụ: `PB001,Cấp cứu,Cấp cứu,6`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ma_phong_ban` | chuỗi | KHOÁ | Mã khoa, vd `PB001`. Mọi fact join về đây. |
| `ten_phong_ban` | chuỗi | bắt buộc | Tên hiển thị trên màn hình. |
| `loai_phong_ban` | chuỗi | được trống | Nội trú / Ngoại trú / Cấp cứu. |
| `so_giuong` | số nguyên | được trống | Số giường kế hoạch của khoa. |

**`dim_nhan_vien.csv`** — Ví dụ: `NV001,Cao Thị Bích Hiền,BS điều trị,Cấp cứu,PB001,Nữ`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ma_nhan_vien` | chuỗi | KHOÁ | vd `NV001`. |
| `ten_nhan_vien` | chuỗi | bắt buộc | |
| `vai_tro` | chuỗi | bắt buộc | **CÓ NGỮ NGHĨA, không phải nhãn tự do.** Bảng CLS lọc theo chuỗi này: `BS điều trị` (dùng cho `fact_ket_qua_xn.ma_bs_dieu_tri`), `BS đọc` (`fact_cdha.ma_bs_doc`), ngoài ra `BS phẫu thuật`, `BS gây mê`, `Điều dưỡng`, `KTV`. Gõ khác một dấu là màn hình lọc ra rỗng. |
| `khoa` | chuỗi | được trống | **TÊN** khoa (nhãn). Không dùng để join. |
| `ma_khoa` | chuỗi | được trống | **MÃ** khoa → `dim_phong_ban.ma_phong_ban`. Đây mới là cột để join. |
| `gioi_tinh` | chuỗi | được trống | Nam / Nữ. |

**`dim_benh_nhan.csv`** — Ví dụ: `BN001,Phan Thị Thu Chi,Nữ,1984-02-01,"Số 19, P. Hai Bà Trưng, Hà Nội",0985404512,DN119368328562`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ma_benh_nhan` | chuỗi | KHOÁ | vd `BN001`. |
| `ten_benh_nhan` | chuỗi | bắt buộc | |
| `gioi_tinh` | chuỗi | được trống | Nam / Nữ. |
| `ngay_sinh` | ngày | được trống | `YYYY-MM-DD`. **Không bị tịnh tiến** — tuổi giữ nguyên qua mọi lần reset. |
| `dia_chi` | chuỗi | được trống | Có dấu phẩy thì bọc `"..."`. |
| `so_dien_thoai` | chuỗi | được trống | Format cột là *Text* kẻo Excel ăn mất số 0 đầu. |
| `so_bhyt` | chuỗi | được trống | |

**`dim_date.csv`** — Ví dụ: `20260423,2026-04-23,23,4,2,2026,Thứ Năm,false,false`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ngay_key` | khoá ngày | bắt buộc¹ | `YYYYMMDD`. Mọi `date_key_*` của fact trỏ về đây. |
| `ngay_day_du` | ngày | bắt buộc | `YYYY-MM-DD`. |
| `ngay` · `thang` · `quy` · `nam` | số nguyên | bắt buộc¹ | |
| `thu_trong_tuan` | chuỗi | bắt buộc¹ | `Thứ Hai`…`Chủ Nhật`. |
| `is_cuoi_tuan` · `is_ngay_le` | bool | bắt buộc¹ | |

¹ Nạp bằng `seed_reset.py` thì 8 cột này được **tính lại** từ `ngay_day_du`, để
trống cũng được. **Bảng này phải phủ hết mọi ngày xuất hiện trong các fact** —
thiếu một ngày là join ra rỗng ở đúng ngày đó.

### M01 — Khám chữa bệnh

**`fact_kham_chua_benh.csv`** — GRAIN: 1 lượt khám (1 sổ khám).
Ví dụ (ca cấp cứu đang chờ, chưa phân công BS):
`SK20260727-0001,BN032,Ngô Thị Hoài Hạnh,,PB001,1,6,1,Chưa có y lệnh,true,false,false,2026-07-27T11:18:00,,,,,,,,,`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `so_kham_benh_id` | chuỗi | KHOÁ | vd `SK20260727-0001`. Phần `YYYYMMDD` được vá khi tịnh tiến. |
| `benh_nhan_ma` | chuỗi | bắt buộc | → `dim_benh_nhan`. |
| `benh_nhan_ten` | chuỗi | bắt buộc | Chép tên tại thời điểm khám. |
| `ma_nhan_vien` | chuỗi | được trống | BS khám → `dim_nhan_vien`. **Trống = chưa phân công** — nguồn của `/emergency-unassigned`. |
| `ma_phong_ban` | chuỗi | bắt buộc | → `dim_phong_ban`. |
| `trang_thai_kham_id` | số nguyên | được trống | 1 chờ · 2 đang khám · 3 khám xong. |
| `trang_thai_xn_id` | số nguyên | được trống | → `dim_trang_thai_xn` (6 = không có XN). |
| `ma_tt_thanh_toan` | số nguyên | được trống | → `dim_tt_thanh_toan`. |
| `trang_thai_ylenh_thuoc` | chuỗi | được trống | vd `Chưa có y lệnh`. |
| `is_ca_cap_cuu` | bool | bắt buộc | |
| `is_phan_cong_KCB` | bool | bắt buộc | Giữ nguyên cách viết hoa `KCB`. |
| `trang_thai_nhap_vien` | bool | được trống | Lượt khám này có dẫn tới nhập viện không — cầu nối M01 → M02. |
| `time_dang_ky_kham` | thời điểm | bắt buộc | Đã vào sổ là chắc chắn có. |
| `time_bat_dau_kham` | thời điểm | được trống | **Chờ khám = mốc này − `time_dang_ky_kham`.** Đang chờ thì để trống. |
| `time_chi_dinh_cls` · `time_lay_mau` · `time_chay_may_xn` · `time_tra_ket_qua_xn` · `time_ra_ylenh` · `time_thanh_toan` · `time_xuat_thuoc` · `time_hoan_thanh` | thời điểm | được trống | Các bước sau; chưa tới bước nào thì trống bước đó. **Phải tăng dần** theo đúng thứ tự này. |

### M02 — Nội trú & giường

**`dim_giuong_benh.csv`** — Ví dụ: `G001,P101,Hồi sức,true`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ma_giuong_benh` | chuỗi | KHOÁ | vd `G001`. |
| `ma_buong` | chuỗi | bắt buộc | vd `P101`. |
| `loai_giuong` | chuỗi | bắt buộc | Thường / Dịch vụ / Hồi sức. |
| `is_su_dung` | bool | được trống | Trạng thái **tức thời**. Phải khớp đúng tập giường đang có sự kiện mở bên `fact_giuong_thay_doi` (xem §6). |

**`fact_dieu_tri.csv`** — GRAIN: 1 đợt nằm viện.
Ví dụ: `900001,BN047,PB007,NV008,G039,2026-07-19T15:29:00,1,,8.35,false`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `luot_dieu_tri_id` | số nguyên | KHOÁ | Một bệnh nhân có thể có nhiều đợt. |
| `ma_benh_nhan` · `ma_phong_ban` · `ma_bac_si_dt` · `ma_giuong_benh` | chuỗi | bắt buộc | → `dim_benh_nhan` / `dim_phong_ban` / `dim_nhan_vien` / `dim_giuong_benh`. |
| `time_nhap_vien_dt` | thời điểm | bắt buộc | |
| `trang_thai` | số nguyên | bắt buộc | `1` đang điều trị · `0` xuất viện → `dim_trang_thai_dt`. |
| `time_ra_vien` | thời điểm | được trống | **Trống ⇔ `trang_thai = 1`.** |
| `so_ngay_dt` | số thực | được trống | Số ngày nằm (vd `8.35`). |
| `is_nguy_kich` | bool | được trống | Chỉ ca **còn nằm** mới nguy kịch được. |

**`fact_giuong_thay_doi.csv`** — GRAIN: 1 sự kiện gán/đổi/giải phóng giường.
Ví dụ: `770001,900001,BN047,1,PB007,G039,2026-07-19T15:29:00,,8.35,Nhập viện nội trú`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `thay_doi_giuong_id` | số nguyên | KHOÁ | |
| `luot_dieu_tri_id` | số nguyên | bắt buộc | → `fact_dieu_tri`. |
| `ma_benh_nhan` | chuỗi | bắt buộc | |
| `loai_su_kien_giuong_id` | số nguyên | bắt buộc | 1 gán · 2 đổi · 3 giải phóng. |
| `ma_phong_ban` · `ma_giuong_benh` | chuỗi | bắt buộc | |
| `time_bat_dau_nam` | thời điểm | bắt buộc | |
| `time_ket_thuc_nam` | thời điểm | được trống | **Trống = giường ĐANG có người nằm.** Đây là thứ BOR đếm. |
| `so_ngay_dt` | số thực | được trống | |
| `reason` | chuỗi | được trống | Lý do đổi/giải phóng. |

**`fact_giuong_hang_ngay_snapshot.csv`** — GRAIN: 1 giường × 1 ngày.
Ví dụ: `1,20260722,G001,PB001,false,,,0.0`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `snapshot_key` | số nguyên | KHOÁ | Tự đánh số. |
| `ngay_key` | khoá ngày | bắt buộc | → `dim_date`. |
| `ma_giuong_benh_key` · `ma_phong_ban` | chuỗi | bắt buộc | |
| `da_su_dung_flag` | bool | bắt buộc | Giường có người nằm trong ngày đó. |
| `ma_benh_nhan_key` | chuỗi | được trống | Trống nếu giường trống. |
| `luot_dieu_tri_id` | số nguyên | được trống | Trống nếu giường trống. |
| `so_gio_su_dung` | số thực | được trống | Số giờ bị chiếm trong ngày (0–24). |

### M03 — Cận lâm sàng

**`dim_nhom_xn.csv`**: `ma_nhom_xn` (KHOÁ, vd `NHOM_HH`) · `ten_nhom_xn` (bắt
buộc) · `tat_tieu_chuan_phut` (số nguyên, được trống) — **ngưỡng cam kết** TAT
của cả nhóm, không phải số đo.

**`dim_xet_nghiem.csv`** — Ví dụ: `XN_CBC,Tổng phân tích tế bào máu,NHOM_HH,10^9/L,4.0,10.0`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ma_dv_xn` | chuỗi | KHOÁ | vd `XN_GLU`. ⚠️ Bên `fact_ket_qua_xn` cột này tên là `ma_xn`. |
| `ten_xn` | chuỗi | bắt buộc | |
| `ma_nhom_xn` | chuỗi | bắt buộc | → `dim_nhom_xn`. |
| `don_vi` | chuỗi | được trống | vd `mmol/L`. |
| `ref_low` · `ref_high` | số thực | được trống | Khoảng **tham chiếu** (bình thường). Ngoài khoảng = bất thường, chưa chắc nguy kịch. |

**`dim_nguong_critical.csv`** — ngưỡng **nguy kịch**, thưa hơn `dim_xet_nghiem`
(không phải XN nào cũng có). Ví dụ: `XN_K,2.5,6.5,mmol/L`, `XN_TRO,,0.5,ng/mL`
(chỉ có ngưỡng trên).

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ma_xn` | chuỗi | KHOÁ | ⚠️ Trỏ `dim_xet_nghiem.ma_dv_xn` nhưng **lệch tên cột**. |
| `critical_low` · `critical_high` | số thực | được trống | Phải **rộng hơn** `ref_low`/`ref_high` của cùng XN. |
| `don_vi` | chuỗi | được trống | Lặp lại để đối chiếu. |

**`dim_dich_vu_cdha.csv`**: `ma_dv_cdha` (KHOÁ, vd `CT_SO_NAO`) · `ten_dv_cdha`
(bắt buộc) · `ma_modality` (bắt buộc → `dim_nhom_dv_cdha.ma_nhom_dv_cdha`, ⚠️
lệch tên) · `tat_tieu_chuan_phut` (được trống).

**`dim_time.csv`**: `time_key` (KHOÁ, **HHMM dạng SỐ** — `1430`, không phải chuỗi
`"14:30"`, và `0930` sẽ thành `930`) · `gio` · `phut` (bắt buộc) · `khung_gio`
(được trống, vd `Ca chiều`).

**`fact_ket_qua_xn.csv`** — GRAIN: 1 chỉ số XN của 1 phiếu.
Ví dụ (đang chạy máy, chưa trả KQ):
`1,BN040,XN_TRO,NV001,PB001,TT_XN_TH,20260727,,MAU202607270001,PCD202607270001,,,ng/mL,0.0,0.04,,0.5,false,false,2026-07-27T10:54:00,2026-07-27T11:02:00,2026-07-27T11:53:00,,`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `id_kq_xn` | số nguyên | KHOÁ | |
| `ma_benh_nhan` | chuỗi | bắt buộc | |
| `ma_xn` | chuỗi | bắt buộc | → `dim_xet_nghiem.ma_dv_xn`. |
| `ma_bs_dieu_tri` | chuỗi | bắt buộc | → `dim_nhan_vien`, **`vai_tro = BS điều trị`**. |
| `ma_khoa_cd` | chuỗi | bắt buộc | Khoa chỉ định → `dim_phong_ban`. |
| `ma_trang_thai_cls` | chuỗi | bắt buộc | → `dim_trang_thai_cls` **loại `XN`** (`TT_XN_*`). |
| `date_key_chi_dinh` | khoá ngày | bắt buộc | Loader suy lại từ `t_chi_dinh` nếu có. |
| `date_key_tra_kq` | khoá ngày | được trống | Trống = chưa trả KQ. Suy lại từ `t_tra_kq`. |
| `ma_mau` · `ma_phieu_cd` | chuỗi | được trống | Barcode mẫu / mã phiếu (có nhúng ngày, được vá khi tịnh tiến). |
| `gia_tri_so` | số thực | được trống | XN định lượng. |
| `gia_tri_text` | chuỗi | được trống | XN định tính (`Dương tính`). Một chỉ số dùng **một trong hai**. |
| `don_vi` | chuỗi | được trống | |
| `ref_low` · `ref_high` · `critical_low` · `critical_high` | số thực | được trống | **Chép từ dim tại thời điểm trả KQ** (ảnh chụp), cố ý không join lại. |
| `is_critical` | bool | được trống | Nên đúng với việc `gia_tri_so` có vượt `critical_*` hay không. |
| `is_abnormal` | bool | được trống | Ngoài khoảng `ref_low..ref_high`. |
| `t_chi_dinh` | thời điểm | được trống | |
| `t_lay_mau` | thời điểm | được trống | **t0 của TAT.** |
| `t_thuc_hien` | thời điểm | được trống | |
| `t_tra_kq` | thời điểm | được trống | Mốc kết thúc TAT. Trống = còn trong hàng chờ CLS. |
| `tat_phut` | số nguyên | được trống | = `t_tra_kq − t_lay_mau` tính bằng phút. Điền tay, hệ thống không tự tính. |

**`fact_cdha.csv`** — GRAIN: 1 ca chẩn đoán hình ảnh. Cùng bộ cột với XN nhưng
**không có bước lấy mẫu**. Ví dụ (mới chỉ định):
`1,BN023,XQ_NGUC,MOD_XQ,NV035,PB007,TT_HA_CD,20260727,,PCD202607270001,ACC2026072700001,2026-07-27T11:58:00,,,`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `id_cdha` | số nguyên | KHOÁ | |
| `ma_benh_nhan` | chuỗi | bắt buộc | |
| `ma_dv_cdha` | chuỗi | bắt buộc | → `dim_dich_vu_cdha`. |
| `ma_modality` | chuỗi | bắt buộc | → `dim_nhom_dv_cdha`. Phải khớp modality của chính dịch vụ đó. |
| `ma_bs_doc` | chuỗi | bắt buộc | → `dim_nhan_vien`, **`vai_tro = BS đọc`**. |
| `ma_khoa_cd` | chuỗi | bắt buộc | |
| `ma_trang_thai` | chuỗi | bắt buộc | → `dim_trang_thai_cls` **loại `CĐHA`** (`TT_HA_*`). ⚠️ Cột này tên khác bên XN. |
| `date_key_chi_dinh` | khoá ngày | bắt buộc | |
| `date_key_tra_kq` | khoá ngày | được trống | Trống = chưa trả KQ. |
| `ma_phieu_cd` · `accession_number` | chuỗi | được trống | Accession DICOM. |
| `t_chi_dinh` · `t_thuc_hien` · `t_tra_kq` | thời điểm | được trống | |
| `tat_phut` | số nguyên | được trống | |

**`fact_pacs_storage.csv`** — GRAIN: dung lượng PACS tại (ngày, giờ). Không phải
dữ liệu bệnh nhân. Ví dụ: `20260718,0,12400.69,20000.0,62.0`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `date_key` | khoá ngày | bắt buộc | → `dim_date.ngay_key`. Khoá **ghép** với cột dưới; không có cột PK riêng, ingest tự dựng. |
| `time_key` | số nguyên | bắt buộc | HHMM → `dim_time`. |
| `dung_luong_da_dung_gb` · `tong_dung_luong_gb` | số thực | được trống | |
| `ty_le_su_dung` | số thực | được trống | %, tự tính `đã dùng / tổng × 100` rồi điền. |

### M04 — Phẫu thuật & gây mê

**`dim_dich_vu.csv`** (dịch vụ **phẫu thuật**, đừng lẫn với `dim_dich_vu_cdha`):
`ma_dv_phau_thuat` (KHOÁ, vd `DV_PT01`) · `ten_dv_phau_thuat` (bắt buộc) ·
`time_tieu_chuan_phau_thuat` (số nguyên phút, được trống) — ngưỡng để biết ca có
kéo dài quá mức không.

**`dim_vat_tu.csv`**: `ma_vat_tu` (KHOÁ, vd `VT001`) · `ten_vat_tu` (bắt buộc) ·
`nhom_vat_tu` (được trống: `Dụng cụ` / `Tiêu hao` / `Cấy ghép`) · `dvt_ma` (được
trống → `dim_dvt`).

**`fact_phau_thuat.csv`** — GRAIN: 1 ca mổ. Ví dụ:
`PT20260429-001,BN003,Mai Bá Dũng,PB004,OR_06,DV_PT07,Cắt u tuyến giáp,Nội soi hỗ trợ,Gây mê nội khí quản,2026-04-29T14:00:00,2026-04-29T15:17:00,75,2,NV026,NV022,NV041,NV030,NV048,NV048,NV043,0,0,20260429`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `ca_phau_thuat_id` | chuỗi | KHOÁ | vd `PT20260727-001`. Phần ngày được vá khi tịnh tiến. |
| `benh_nhan_ma` · `benh_nhan_ten` | chuỗi | bắt buộc | |
| `ma_phong_ban` | chuỗi | bắt buộc | Khoa của ca mổ — thiếu thì mọi thống kê theo khoa không tính được. |
| `ma_phong_mo` | chuỗi | bắt buộc | → `dim_phong_mo`. |
| `ma_dich_vu` | chuỗi | bắt buộc | → `dim_dich_vu.ma_dv_phau_thuat` (⚠️ lệch tên). |
| `ten_dich_vu` | chuỗi | bắt buộc | Chép tên tại thời điểm mổ. |
| `phuong_phap_pttt` | chuỗi | được trống | Mổ mở / Nội soi / Nội soi hỗ trợ… |
| `phuong_phap_vo_cam` | chuỗi | được trống | Gây mê nội khí quản / Gây tê tủy sống… |
| `time_bat_dau_phau_thuat` | thời điểm | bắt buộc | |
| `time_ket_thuc_phau_thuat` | thời điểm | được trống | **Trống = ca ĐANG MỔ.** |
| `time_tieu_chuan_phau_thuat` | số nguyên | được trống | Chép ngưỡng phút từ `dim_dich_vu` (ảnh chụp). |
| `ma_trang_thai_phong_mo` | số nguyên | được trống | 1 vệ sinh · 2 sẵn sàng · 3 đang mổ. |
| `bac_si_pt` | chuỗi | bắt buộc | → `dim_nhan_vien`. |
| `phu_mo_1` · `phu_mo_2` | chuỗi | được trống | Ca không có phụ mổ 2 thì để trống. |
| `bac_si_gay_me` | chuỗi | bắt buộc | |
| `phu_me_1` · `phu_me_2` · `dieu_duong` | chuỗi | được trống | |
| `ma_tt_tai_bien` | số nguyên | được trống | → `dim_tai_bien`. **Không tai biến thì điền `0`, đừng để trống.** |
| `ma_tinh_trang_tv` | số nguyên | được trống | → `dim_tu_vong`. Không tử vong thì điền `0`. |
| `ngay_key` | khoá ngày | bắt buộc | Loader suy lại từ `time_bat_dau_phau_thuat`. |

**`fact_vat_tu_phau_thuat.csv`** — GRAIN: 1 **dòng vật tư** trên 1 ca mổ.
Ví dụ: `PT20260429-001-01,PT20260429-001,VT001,Găng tay phẫu thuật vô khuẩn,8,DVT01`

| Cột | Kiểu | Trống? | Ý nghĩa |
|---|---|---|---|
| `vat_tu_ca_mo_id` | chuỗi | KHOÁ | Quy ước `<ca_phau_thuat_id>-<NN>`, vd `PT20260727-001-03`. |
| `ca_phau_thuat_id` | chuỗi | bắt buộc | → `fact_phau_thuat`. |
| `ma_vat_tu` | chuỗi | bắt buộc | → `dim_vat_tu`. |
| `ten_vat_tu` | chuỗi | bắt buộc | Chép tên tại thời điểm dùng. |
| `so_luong` | số nguyên | bắt buộc | Dùng nhiều lần trong ca thì **cộng dồn vào một dòng**. |
| `dvt_ma` | chuỗi | được trống | → `dim_dvt`. |

**Không có cột ngày** — ngày của dòng vật tư lấy bằng join `ca_phau_thuat_id`
sang `fact_phau_thuat`.

---

## 6. Bất biến nghiệp vụ — thứ quyết định màn hình có ra số đúng hay không

Nhập đủ cột mà phá mấy luật này thì API vẫn nạp OK, chỉ có widget ra số vô lý.

**M01 — hàng chờ khám**
- Ca đang chờ: `trang_thai_kham_id = 1`, `time_bat_dau_kham` trống. Chờ khám TB
  chỉ tính các ca này và chỉ trong ngày `time_dang_ky_kham = hôm nay`.
- Ca cấp cứu chưa phân công (widget `/emergency-unassigned`): `is_ca_cap_cuu =
  true` **và** `is_phan_cong_KCB = false` **và** `ma_nhan_vien` **trống**. Cả ba
  phải cùng lúc.
- Muốn có ca cấp cứu để test: nhớ để vài lượt trong **ngày neo** (§2), không thì
  card "Ca cấp cứu hôm nay" bằng 0.

**M02 — giường**
- **Mỗi giường đang có người nằm có ĐÚNG MỘT sự kiện mở** trong
  `fact_giuong_thay_doi` (`time_ket_thuc_nam` trống). Hai sự kiện mở trên cùng
  một giường ⇒ BOR sai ngay.
- `dim_giuong_benh.is_su_dung = true` phải **trùng khít** tập giường đó. BOR =
  `count(distinct giường có sự kiện mở) / count(dim_giuong_benh)`.
- Ca chuyển giường: sự kiện cũ phải được đóng (`time_ket_thuc_nam` = lúc chuyển)
  trước khi mở sự kiện mới loại `2`. Sự kiện đang mở của họ mang loại `2`, không
  phải `1` — đừng lọc theo loại khi đếm.
- `fact_dieu_tri.trang_thai = 1` ⇔ `time_ra_vien` trống. Chỉ ca còn nằm mới
  `is_nguy_kich = true`.

**M03 — cận lâm sàng**
- Hàng chờ CLS = số dòng có `t_tra_kq` (và `date_key_tra_kq`) trống. Muốn widget
  có số thì để vài dòng dở dang trong ngày neo.
- Trạng thái phải đúng loại: XN dùng `TT_XN_*`, CĐHA dùng `TT_HA_*`. Gán chéo là
  join `loai = 'XN'` / `'CĐHA'` rơi mất dòng.
- `ma_bs_dieu_tri` phải là nhân viên có `vai_tro = 'BS điều trị'`;
  `ma_bs_doc` phải `vai_tro = 'BS đọc'`.
- Ngưỡng chép xuống fact nên nhất quán: `critical_low < ref_low ≤ ref_high <
  critical_high`, và `is_abnormal` / `is_critical` khớp với `gia_tri_so`.

**M04 — phòng mổ**
- Ca đang mổ = `time_ket_thuc_phau_thuat` trống **và**
  `ma_trang_thai_phong_mo = 3`. Một phòng mổ chỉ được có một ca đang mổ.
- `time_ket_thuc > time_bat_dau`; so với `time_tieu_chuan_phau_thuat` để ra ca
  kéo dài.
- **Mọi ca phải có `ma_tt_tai_bien` và `ma_tinh_trang_tv`** (0 nếu không) — tỷ lệ
  đếm `<> 0`, để trống là ca đó biến mất khỏi mẫu số.
- Mỗi ca mổ nên có ít nhất một dòng vật tư, và vật tư phải **hợp với cách mổ**:
  ca nội soi có bộ nội soi + trocar, mổ mở có bộ mổ mở, thay van có van, thoát vị
  có lưới. Không thì widget kiểm kê hiện ra cảnh "mổ mở dùng trocar".
- Trong một ca, **mỗi mã vật tư chỉ một dòng** (dùng nhiều lần thì cộng `so_luong`).

**Chung**
- Mọi mã trong fact phải tồn tại ở dim tương ứng. Join là `LEFT JOIN` nên mã lạ
  không làm rơi dòng — nó hiện ra `—` / `null` trên màn hình, khó phát hiện hơn.
- `dim_date` phải phủ mọi `ngay_key` / `date_key_*` có trong fact.

---

## 7. Nạp dữ liệu đã nhập

**Xem trước, không đụng dữ liệu** (kiểm header + kiểu + đếm dòng):

```bash
cd hdos/kafka-flink/hdos-serving
../.venv/bin/python tools/seed_reset.py --seed-dir seed-template \
    --base-url http://192.168.100.60:8000 --no-shift --dry-run
```

Sai kiểu hay lệch header, lệnh này báo đúng **tên bảng + số dòng + tên cột** rồi
dừng — sửa xong chạy lại tới khi sạch.

**Nạp thật** (xoá sạch 33 bảng silver + raw mock rồi nạp lại):

```bash
../.venv/bin/python tools/seed_reset.py --seed-dir seed-template \
    --base-url http://192.168.100.60:8000 --no-shift
```

Bỏ `--no-shift` nếu nhập theo **cách A** (mốc neo). Thêm `--only <bảng>` để nạp
lại một bảng, `--skip-wipe` để chỉ nạp đè (upsert theo khoá chính).

**Muốn `make seed-reset` dùng bộ này luôn** thì chép đè bộ mock rồi build lại
image (thư mục `seed/` được COPY vào image, không mount):

```bash
cp seed-template/*.csv seed/
cd .. && docker compose up -d --build hdos-serving && make seed-reset
```

**Kiểm sau khi nạp** — vài truy vấn nhanh trên Trino (`make trino`):

```sql
SELECT count(*) FROM hdos_silver.hdos_silver.fact_kham_chua_benh;
-- giường đang nằm phải khớp dim
SELECT (SELECT count(DISTINCT ma_giuong_benh) FROM hdos_silver.hdos_silver.fact_giuong_thay_doi
        WHERE time_ket_thuc_nam IS NULL) AS su_kien_mo,
       (SELECT count(*) FROM hdos_silver.hdos_silver.dim_giuong_benh
        WHERE is_su_dung = true) AS dim_dang_dung;
-- mã lạ không có trong dim
SELECT f.ma_phong_ban FROM hdos_silver.hdos_silver.fact_kham_chua_benh f
LEFT JOIN hdos_silver.hdos_silver.dim_phong_ban d ON d.ma_phong_ban = f.ma_phong_ban
WHERE d.ma_phong_ban IS NULL GROUP BY 1;
```

Bộ mock cũ vẫn nằm ở `seed/` để đối chiếu khi phân vân một cột nên trông thế nào
— xem `seed/README.md`.
