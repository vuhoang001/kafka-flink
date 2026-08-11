# `seed/` — bộ dữ liệu mock LIÊN THÔNG (CSV)

56 file CSV = 56 bảng của luồng ingest (39 dim + 17 fact, phủ **M01 · M02 · M03 ·
M04 · M06 · M07 · M10**). Tổng **~4.150 dòng**.

Toàn bộ fact sinh ra từ **MỘT dân số 50 bệnh nhân**, mỗi người mang đúng một
**kịch bản hành trình**. Nhờ vậy bệnh nhân hiện "chờ CLS" ở M01 thì **chắc chắn**
có dòng trong `fact_ket_qua_xn`; ca mổ ở M04 **chắc chắn** thuộc một bệnh nhân
đang có giường ở M02; vật tư dùng trong ca mổ **chắc chắn** nằm trong danh mục
kho M07 và tồn kho giảm đúng bằng phần đã tiêu hao. Từ 30/07/2026 thêm một mắt
xích nữa: **mỗi đồng doanh thu của M06 truy ngược được về một lượt khám, một xét
nghiệm, một ca mổ hay một ngày giường có thật** — `fact_thu_ngan` sinh ra từ
`fact_chi_dinh_dich_vu`, mà bảng đó lại sinh ra từ chính các fact của M01–M04.

## Dùng

```bash
python tools/seed_build.py     # sinh lại CSV (tất định theo --seed)
python tools/seed_check.py     # KIỂM 217 bất biến — chạy TRƯỚC KHI NẠP
make seed-reset-dry            # xem sẽ xoá gì / nạp gì
make seed-reset                # xoá sạch 56 bảng silver + raw rồi nạp lại
```

`seed_check.py` là thứ biến "dữ liệu chuẩn" từ lời hứa thành chuyện chứng minh
được. Sửa CSV hay sửa bộ sinh thì **chạy nó trước khi nạp**.

> **CSV không còn là nguồn duy nhất.** Cùng bộ dữ liệu này còn có một bản trong
> **MySQL** đóng vai hệ nguồn (`make mysql-up && make mysql-load`), để nạp bằng
> `seed_reset.py --source mysql`. CSV vẫn là nơi bộ mock được **viết ra và
> commit**; MySQL là bản sao có schema, dựng lại từ CSV trong một lệnh. Sửa CSV
> xong nhớ `make mysql-load` cho hai bên khớp lại — `make mysql-check` sẽ nói.
> Chi tiết: [../mysql/README.md](../mysql/README.md).

## Vì sao viết lại (28/07/2026)

Bộ cũ có 20.000 dòng và *trông như* liên thông — mọi tập bệnh nhân giao nhau
50/50. Nhưng đó là **bão hoà**, không phải quan hệ nhân quả:

| Triệu chứng | Thực tế |
|---|---|
| 1.695 lượt khám / 50 BN | **34 lượt khám mỗi người** |
| 1.655 ca mổ / 50 BN | **33 ca mổ mỗi người** |
| Ca mổ ↔ đợt nội trú | Không có liên kết — `fact_phau_thuat` bốc BN ngẫu nhiên |
| Vật tư ca mổ ↔ danh mục kho | **0/15 mã khớp** (`VT001…` vs `VT0401…`) |

Với mật độ đó, mọi trạng thái đều xuất hiện — nhưng vì may rủi, nên **không có
cách nào biết một trạng thái vắng mặt là do dữ liệu hay do truy vấn hỏng**.

## 14 kịch bản hành trình (`KICH_BAN` trong `seed_build.py`)

Độ phủ trạng thái là **hệ quả của cấu trúc**, không phải của may rủi.

| Nhóm | Kịch bản | BN |
|---|---|---|
| Ngoại trú (24) | chờ khám · **cấp cứu chưa phân công** · cấp cứu đang khám · đang khám · xong không CLS · XN đang chờ (đủ 3 bậc) · XN đã trả (**critical** + bất thường) · có CĐHA | 3·3·2·4·4·3·3·2 |
| Nội trú (26) | đang điều trị (có ca **nguy kịch**) · mổ xong · **đang mổ** · **tai biến** (đủ mã 1·2·3) · **tử vong** (mã 1·2) · đã ra viện | 8·6·2·3·2·5 |

## M10 — phần KHÔNG đi ra từ dân số 50 bệnh nhân

9 bảng của Chất lượng & ATNB (thêm 29/07/2026) là ngoại lệ có chủ ý: chúng **không
suy ra được** từ lượt khám hay ca mổ. 83 tiêu chí chất lượng do phòng QLCL chấm
theo quý, giám sát nhiễm khuẩn do phòng KSNK nộp theo tháng, sự cố y khoa do người
trực báo cáo — ba nguồn NHẬP LIỆU, không phải dẫn xuất của hoạt động khám chữa bệnh.
Chỗ duy nhất nối với phần còn lại là **mã khoa** (`DEPTS`), nên bảng "theo khoa"
vẫn join được.

| Bảng | Dòng | Ghi chú |
|---|---|---|
| `dim_tieu_chi_chat_luong` | 83 | **Nguyên văn QĐ 6858/QĐ-BYT** (A19 · B14 · C35 · D11 · E4) |
| `dim_phan_tieu_chi_cl` · `dim_chi_tieu_ksnk` | 5 · 6 | 6 chỉ tiêu KSNK: CLABSI · CAUTI · VAP · SSI · HAI_CHUNG · VST |
| `dim_ky_danh_gia` | 10 | 4 quý (83 tiêu chí) + 6 tháng (KSNK) trong CÙNG một danh mục |
| `dim_loai_su_co` · `dim_trang_thai_rca` | 4 · 4 | NC0–NC3 · 4 bậc tiến trình RCA |
| `fact_danh_gia_tieu_chi_chat_luong` | 332 | 83 tiêu chí × 4 quý, chấm ở cấp `TOAN_VIEN` |
| `fact_giam_sat_nhiem_khuan` | 54 | 6 chỉ tiêu × 6 tháng × các khoa được giám sát |
| `fact_su_co_y_khoa` | 28 | 3 tháng gần nhất, tháng neo dày hơn (12 ca) |

**⚠️ MÃ KỲ KHÔNG TỊNH TIẾN.** `"2026-Q3"` là một chuỗi, `seed_reset` không đụng tới
nó (dịch kỳ theo ngày cần số học tháng/quý và phải tính lại `ten_ky`/`nam`/`so_ky`
— đổi lấy rất ít). `ngay_bat_dau`/`ngay_ket_thuc` vì thế cũng nằm trong
`NO_SHIFT_COLS`: dịch một nửa thì quý 2 bắt đầu ngày 03/04, kỳ tự mâu thuẫn với mã
của nó. Hệ quả đã biết: reset sau vài tháng thì dữ liệu ca mổ/khám trôi sang tháng
khác trong khi kỳ vẫn ghi 2026-Q3 — nên **mọi truy vấn M10 neo theo KỲ MỚI NHẤT CÓ
DỮ LIỆU**, không theo `current_date`.

## Bốn mối nối giữa các module

1. **M01 → M02** — bệnh nhân nội trú đều có lượt khám với `trang_thai_nhap_vien = true`.
2. **M01 → M03** — XN/CĐHA sinh từ mốc `time_chi_dinh_cls` của chính lượt khám đó.
3. **M02 → M04** — ca mổ gắn với đợt nội trú cụ thể; giờ mổ **luôn sau** giờ nhập viện.
4. **M04 → M07** — `fact_vat_tu_phau_thuat` dùng **chung bộ mã** với `dim_thuoc_vtyt`,
   và chênh lệch tồn giữa hai ngày chốt bằng **đúng** số lượng đã tiêu hao (trừ vào
   lô hạn sớm nhất — FEFO). Kiểm được bằng một câu SQL.

## Khoa · dịch vụ · chẩn đoán SUY TỪ HỒ SƠ BỆNH NHÂN (03/08/2026)

Bốn nhóm bất biến đầu chỉ hỏi *"dữ liệu có tự mâu thuẫn không"*. Bộ seed trước
**đạt hết** chúng trong khi vẫn chứa:

| Thấy trên màn hình | Vì sao |
|---|---|
| Bé 4 tuổi nằm Nội tổng hợp · cụ ông 72 tuổi khám ở Nhi khoa | khoa bốc bằng `rng.choice`, không đọc tuổi |
| Bệnh nhân **nam** nằm khoa Sản · "mổ lấy thai" cho bé trai 9 tuổi và cụ bà 85 tuổi | dịch vụ mổ bốc trong cả 8 dịch vụ |
| Hồ sơ BHYT: bệnh nhân nam 2 tuổi — *"đẻ một thai bằng mổ lấy thai"* | mã ICD bốc theo khoa, không lọc giới/tuổi |
| Kíp mổ khai 7 vai trò nhưng chỉ 4 người | mỗi vai trò `rng.choice` độc lập |
| Hai ca mổ chồng giờ trong cùng phòng OR_02 · một điều dưỡng ở hai phòng cùng lúc | giờ mổ và phòng bốc độc lập, không có sổ lịch |
| 320/387 lượt khám do bác sĩ **khoa khác** khám | bác sĩ bốc trong cả 20 người |

Khoá ngoại đều hợp lệ nên không bất biến nào bắt được — nhưng mở màn hình ra là
thấy sai ngay, và một con số sai kiểu đó làm người dùng nghi ngờ luôn những con số
đúng nằm cạnh nó. **Nhóm E của `seed_check.py`** ra đời để chặn đúng loại này (15
bất biến mới; bộ seed cũ vỡ cả 15).

Ba luật, khai **một chỗ** trong `seed_build.py` — `seed_check.py`, `simulator.py`
và `sim_check.py` đều đọc từ đó, nên không có đường nào để một bên nới luật mà bên
kia vẫn báo xanh:

1. **`khoa_kham_hop_le(p)` / `khoa_noi_tru_hop_le(p)`** — dưới 16 tuổi ⇒ khoa Nhi;
   khoa Sản chỉ nhận nữ 15–50 tuổi; ca cấp cứu vào khoa Cấp cứu (mọi lứa tuổi).
   Bác sĩ khám / bác sĩ điều trị lấy **trong khoa đó**.
2. **`PT_THEO_KHOA`** — dịch vụ mổ suy từ khoa (Sản chỉ mổ lấy thai, Tim mạch mới
   thay van tim…), và `PP_THEO_DICH_VU` / `VO_CAM_THEO_DICH_VU` suy tiếp từ dịch
   vụ. Vì khoa đã hợp với người bệnh nên "mổ lấy thai cho bệnh nhân nam" hết đường
   dựng được.
3. **`LichMo`** — sổ lịch giữ khoảng bận của **từng phòng mổ và từng người**; mọi
   ca mổ đều xin qua nó, nên kíp 7 người luôn là 7 người khác nhau và không ai có
   mặt ở hai ca chồng giờ.

Cơ cấu tuổi của dân số đặt theo khối (`ke_hoach_tuoi` trong `gen_dims`): 4 bệnh
nhi trong 24 người khối ngoại trú và 4 trong 26 người khối nội trú — dưới trần **8
giường** của khoa Nhi. Sửa `KICH_BAN` mà làm khối nội trú đông bệnh nhi hơn thì bộ
sinh **dừng và báo lỗi**, không lặng lẽ xếp trẻ sang khoa người lớn.

## Số liệu mong đợi trên giao diện

Lệch so với bảng dưới thì **lỗi ở truy vấn, không phải ở dữ liệu**.

| Màn hình | Số liệu |
|---|---|
| **M01** | 50 lượt · cấp cứu **13** · chờ khám TB ~38′ · chờ tối đa ~50′ |
| **M02** | BOR **42%** (21/50 giường) · 26 đợt điều trị (21 đang nằm, 5 đã ra) |
| **M03** | 70 XN · mẫu đang xử lý **9** · TAT HH ~48′ / SH ~44′ / VS ~1046′ · 8 CĐHA · hàng chờ CT **1** |
| **M04** | 8 phòng mổ · ca mổ hôm nay **6/8** · **tai biến 5** · **tử vong 2** |
| **M07** | 50 mã · hết kho A-V **2** · sắp hết **6** · cận date **7 lô** · chip **50/4/6/40** |
| **M10** | 83 tiêu chí **4.24/5** (▲0.18 so Quý 2/2026, **80/83** có số liệu) · sự cố tháng 7 **12** (NC0 5 · NC1 3 · NC2 3 · NC3 1) · HAI Rate **1,97**/1000 (11 ca / 5.593 ngày-nguy cơ) · KSNK kỳ 2026-M07 **2/6 chỉ tiêu vượt ngưỡng** (CLABSI 1,367 > 1,2 · VAP 4,348 > 4,0) |

## Ba cái bẫy đã vấp khi dựng — đừng lặp lại

1. **Bất biến phải kiểm ở đúng lát cắt giao diện đọc.** Bộ kiểm báo xanh (có đủ
   tai biến/tử vong trong bảng) nhưng dashboard vẫn hiện 0 — vì repository m03/m04
   neo theo **ngày mới nhất có dữ liệu**, mà các ca đó rơi vào hôm kia.
2. **Đủ theo từng chiều ≠ đủ theo tổ hợp.** CĐHA có đủ 3 modality và đủ 3 bậc,
   nhưng modality xoay chu kỳ 3 còn bậc cũng chu kỳ 3 nên hai vòng **khoá pha**:
   CT luôn rơi vào bậc chưa chụp ⇒ card "TAT CT" ra 0. Nay dùng `KE_HOACH_CDHA`
   liệt kê tay.
3. **Mốc dở dang phải neo theo `ANCHOR_NOW`.** Ca "đang chờ khám" đăng ký lúc 6h
   sáng thì sau khi loader tịnh tiến, "chờ khám TB" hiện **216 phút**.

## Hai quy ước phải biết trước khi sửa CSV

**1. Mốc neo `2026-07-27 12:00`, loader tự dịch về "bây giờ."** Timestamp dịch cả
ngày + giờ (để "chờ 36 phút" vẫn là 36 phút thật); cột ngày/khoá ngày chỉ dịch
theo ngày. Khoá ngày có timestamp tương ứng được **suy lại** từ timestamp đã dịch
nên luôn khớp. `ngay_sinh` **không** dịch (dịch thì tuổi trôi mỗi lần reset).

**2. Ô trống = NULL.** Loader đổi `""` thành `null` trước khi POST. Cột `str | None`
mà nhận chuỗi rỗng thì silver ghi `''` chứ không phải `NULL`, và mọi điều kiện
`IS NULL` (ca chưa phân công BS, ca đang mổ, giường đang có người) sẽ sai hết.

## Sinh lại

```bash
python tools/seed_build.py            # ghi đè seed/*.csv
python tools/seed_build.py --check    # đối chiếu header với silver.TABLE_SPECS
python tools/seed_check.py            # 217 bất biến
```

`--check` cần pyarrow → chạy trong container:
`docker exec hdos-serving python tools/seed_build.py --check`.

Thêm bảng mới vào bộ seed thì dùng **RNG riêng** (`random.Random(seed + n)`) và gọi
ở **cuối `build()`**, để không xê dịch chuỗi rng của các bảng đã có.

## Tự nhập dữ liệu thay cho bộ này

`../seed-template/` — các file CSV chỉ có header, kèm từ điển trường.
Sinh lại: `python tools/seed_template.py`.
Nạp: `python tools/seed_reset.py --seed-dir seed-template [--no-shift]`.
