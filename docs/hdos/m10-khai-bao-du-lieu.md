# M10 — Khai báo dữ liệu đã sinh, để đối chiếu

> Lập 29/07/2026. Mục đích: **cho phép kiểm lại bộ seed M10 mà không cần đọc code.**
> Mọi con số dưới đây lấy trực tiếp từ `hdos-serving/seed/*.csv` sau khi sinh, không
> phải chép tay. Lệch so với tài liệu này ⇒ hoặc CSV đã bị sửa, hoặc bộ sinh đã đổi.

Bộ seed neo ở **2026-07-27**; khi nạp, loader tịnh tiến ngày/giờ về hôm nay nên các
mốc thời gian trên server sẽ lệch so với bảng này đúng bằng số ngày đã trôi. **Mã kỳ
(`2026-Q3`, `2026-M07`) KHÔNG tịnh tiến** — xem §7.

---

## 1. Chín bảng đã thêm

| # | Bảng | Loại | Dòng | Cột | Khoá upsert |
|---|---|---|---:|---:|---|
| 1 | `dim_loai_su_co` | dim | 4 | 3 | `ma_loai_su_co` |
| 2 | `dim_trang_thai_rca` | dim | 4 | 3 | `ma_trang_thai` |
| 3 | `dim_phan_tieu_chi_cl` | dim | 5 | 4 | `ma_phan` |
| 4 | `dim_tieu_chi_chat_luong` | dim | 83 | 9 | `ma_tieu_chi` |
| 5 | `dim_ky_danh_gia` | dim | 10 | 8 | `ma_ky` |
| 6 | `dim_chi_tieu_ksnk` | dim | 6 | 11 | `ma_chi_tieu_ksnk` |
| 7 | `fact_su_co_y_khoa` | fact | 28 | 8 | `id_su_co` |
| 8 | `fact_danh_gia_tieu_chi_chat_luong` | fact | 332 | 9 | **ghép** (`ma_ky`, `ma_tieu_chi`, `ma_phong_ban`) |
| 9 | `fact_giam_sat_nhiem_khuan` | fact | 54 | 10 | **ghép** (`ma_ky`, `ma_chi_tieu_ksnk`, `ma_phong_ban`) |

**Tổng 526 dòng.** Dùng lại 4 dim có sẵn: `dim_phong_ban`, `dim_nhan_vien`,
`dim_benh_nhan`, `dim_date` — không tạo bản sao.

**Ba khác biệt so với file spec, cần anh xác nhận lại:**

1. **Khoá upsert là mã nghiệp vụ, không phải `id_*` tự tăng.** Spec khai
   `id_tieu_chi`/`id_ky_danh_gia`/`id_chi_tieu_ksnk`/`id_loai_su_co` là surrogate tự
   tăng. Luồng ingest upsert theo khoá do bên gửi mang sang, mà số tự tăng thì nạp
   lại lần hai ra số khác ⇒ **nhân đôi dòng**. Cột `id_*` vẫn giữ và vẫn nạp, chỉ
   không đóng vai khoá. (Riêng `id_tieu_chi` có công dụng thật: nó là **thứ tự công
   bố** trong QĐ6858, dùng để sắp bảng — sắp theo `ma_tieu_chi` thì "C10.1" chen vào
   giữa "C1.1" và "C2.1".)
2. **Hai fact dùng khoá ghép, bên gửi không gửi cột id** — vì mẫu file import của
   phòng QLCL/KSNK không có cột id nào.
3. **`dim_ky_danh_gia` không có cột `id_ky_truoc`** như công thức KPI của spec nhắc.
   Kỳ liền trước suy từ `(loai_ky, nam, so_ky)`.

---

## 2. `dim_tieu_chi_chat_luong` — 83 tiêu chí, chép nguyên văn QĐ 6858/QĐ-BYT

Cơ cấu **khớp đúng văn bản gốc**, kiểm được bằng cách đếm trong quyết định:

| Phần | Tên | Số tiêu chí |
|---|---|---:|
| A | HƯỚNG ĐẾN NGƯỜI BỆNH | 19 |
| B | PHÁT TRIỂN NGUỒN NHÂN LỰC BỆNH VIỆN | 14 |
| C | HOẠT ĐỘNG CHUYÊN MÔN | 35 |
| D | HOẠT ĐỘNG CẢI TIẾN CHẤT LƯỢNG | 11 |
| E | TIÊU CHÍ ĐẶC THÙ CHUYÊN KHOA | 4 |
| | **Tổng** | **83** |

Chia theo **23 chương**:

```
A1:6  A2:5  A3:2  A4:6                                   → A = 19
B1:3  B2:3  B3:4  B4:4                                   → B = 14
C1:2  C2:2  C3:2  C4:6  C5:5  C6:3  C7:5  C8:2  C9:6  C10:2  → C = 35
D1:3  D2:5  D3:3                                          → D = 11
E1:3  E2:1                                                → E = 4
```

- `diem_toi_da` = **5** cho cả 83 dòng · `phien_ban_bo_tieu_chi` = `2.0/QĐ6858-2016`
- `la_tieu_chi_dac_thu = true` cho đúng **4** tiêu chí phần E (E1.1, E1.2, E1.3, E2.1)
- Tên tiêu chí chép **nguyên văn**, không rút gọn — đây là văn bản pháp quy, bệnh viện
  đối chiếu từng mã khi báo cáo Sở Y tế.

> **Cần anh kiểm giúp:** tôi chép 83 tên tiêu chí từ đúng bảng anh gửi. Nếu bản anh
> dùng là bản có sửa đổi/bổ sung sau 2016 thì phải cập nhật lại danh mục này.

---

## 3. `dim_ky_danh_gia` — 10 kỳ (4 quý + 6 tháng chung một danh mục)

| id | ma_ky | ten_ky | loai_ky | nam | so_ky | ngay_bat_dau | ngay_ket_thuc |
|---:|---|---|---|---:|---:|---|---|
| 1 | 2025-Q4 | Quý 4/2025 | QUY | 2025 | 4 | 2025-10-01 | 2025-12-31 |
| 2 | 2026-Q1 | Quý 1/2026 | QUY | 2026 | 1 | 2026-01-01 | 2026-03-31 |
| 3 | 2026-Q2 | Quý 2/2026 | QUY | 2026 | 2 | 2026-04-01 | 2026-06-30 |
| 4 | **2026-Q3** | Quý 3/2026 | QUY | 2026 | 3 | 2026-07-01 | 2026-09-30 |
| 5 | 2026-M02 | Tháng 2/2026 | THANG | 2026 | 2 | 2026-02-01 | 2026-02-28 |
| 6 | 2026-M03 | Tháng 3/2026 | THANG | 2026 | 3 | 2026-03-01 | 2026-03-31 |
| 7 | 2026-M04 | Tháng 4/2026 | THANG | 2026 | 4 | 2026-04-01 | 2026-04-30 |
| 8 | 2026-M05 | Tháng 5/2026 | THANG | 2026 | 5 | 2026-05-01 | 2026-05-31 |
| 9 | 2026-M06 | Tháng 6/2026 | THANG | 2026 | 6 | 2026-06-01 | 2026-06-30 |
| 10 | **2026-M07** | Tháng 7/2026 | THANG | 2026 | 7 | 2026-07-01 | 2026-07-31 |

**In đậm = kỳ hiện hành** của từng nghiệp vụ (kỳ mới nhất *có dữ liệu*).

---

## 4. `dim_loai_su_co` và `dim_trang_thai_rca` — hai danh mục đóng

| ma_loai_su_co | Mô tả |
|---|---|
| NC0 | Sự cố suýt xảy ra (near-miss) — đã được phát hiện và ngăn chặn kịp thời trước khi ảnh hưởng tới người bệnh |
| NC1 | Tổn thương nhẹ — người bệnh tự hồi phục hoặc không cần can thiệp điều trị |
| NC2 | Tổn thương trung bình — cần can thiệp điều trị, kéo dài thời gian nằm viện, có thể ảnh hưởng chức năng tạm thời |
| NC3 | Tổn thương nặng — cần cấp cứu/can thiệp điều trị lớn, gây mất chức năng vĩnh viễn hoặc tử vong |

| ma_trang_thai | Mô tả | la_da_dong |
|---|---|---|
| RCA_DTRA | Đang điều tra | false |
| RCA_PTICH | Đã hoàn thành phân tích nguyên nhân gốc | false |
| RCA_KPHUC | Đã có hành động khắc phục, đang theo dõi hiệu lực | false |
| RCA_DONG | Đã đóng hồ sơ | **true** |

`la_da_dong` là cột **tôi thêm** (spec không có): nó quyết định ô Deadline hiện `DONE`.
Không có nó thì giao diện phải so chuỗi tiếng Việt, và đổi cách diễn đạt mô tả một lần
là hỏng logic.

---

## 5. `dim_chi_tieu_ksnk` — 6 chỉ tiêu

| Mã | Nhóm | Tử số | Mẫu số | Hệ số | Ngưỡng WHO | Ngưỡng nội bộ | Chiều tốt |
|---|---|---|---|---:|---:|---:|---|
| CLABSI | THIET_BI | Số ca NK huyết liên quan catheter TMTT | Số ngày catheter TMTT | 1000 | 1.5 | **1.2** | THAP_TOT |
| CAUTI | THIET_BI | Số ca NK tiết niệu liên quan ống thông | Số ngày lưu ống thông tiểu | 1000 | 2.0 | — | THAP_TOT |
| VAP | THIET_BI | Số ca viêm phổi liên quan thở máy | Số ngày thở máy | 1000 | 5.0 | **4.0** | THAP_TOT |
| SSI | PHAU_THUAT | Số ca nhiễm khuẩn vết mổ | Số ca phẫu thuật trong kỳ | **100** | 2.0 | — | THAP_TOT |
| HAI_CHUNG | **CHUNG** | Số ca NKBV mới mắc | Số ngày nằm viện tích lũy | 1000 | 5.0 | — | THAP_TOT |
| VST | TUAN_THU | Số lượt tuân thủ vệ sinh tay | Số cơ hội vệ sinh tay quan sát | **100** | 80.0 | **85.0** | **CAO_TOT** |

**Hai giá trị tôi tự đặt, cần anh duyệt:**
- `nhom_chi_tieu = CHUNG` cho HAI_CHUNG — spec chỉ liệt kê 3 nhóm
  (THIET_BI/PHAU_THUAT/TUAN_THU) mà không xếp HAI_CHUNG vào đâu. Tôi tách nhóm riêng
  vì nó **đã là số tổng hợp toàn viện**; gộp vào HAI Rate là đếm hai lần.
- Ngưỡng nội bộ 1.2 (CLABSI) / 4.0 (VAP) / 85 (VST) — spec để trống. Đặt chặt hơn WHO
  để nhánh "ưu tiên ngưỡng nội bộ" có dữ liệu chạy qua.

---

## 6. Ba bảng fact — số liệu cụ thể

### 6a. `fact_danh_gia_tieu_chi_chat_luong` — 332 dòng = 83 tiêu chí × 4 quý

Toàn bộ chấm ở cấp viện (`ma_phong_ban = TOAN_VIEN`), `ban_ghi_hieu_luc = true`.

| Kỳ | Dòng | Có điểm | Điểm TB | Phân bố điểm 1/2/3/4/5 |
|---|---:|---:|---:|---|
| 2025-Q4 | 83 | 83 | **3.723** | 1 · 8 · 22 · 34 · 18 |
| 2026-Q1 | 83 | 83 | **3.892** | 1 · 6 · 21 · 28 · 27 |
| 2026-Q2 | 83 | 83 | **4.060** | 1 · 5 · 16 · 27 · 34 |
| 2026-Q3 | 83 | **80** | **4.237** | 0 · 6 · 9 · 25 · 40 |

- Chênh lệch quý gần nhất: **4.237 − 4.060 = +0.177** → card hiện `▲ 0.18`.
- **3 tiêu chí chưa chấm ở kỳ hiện hành**: `B3.3`, `C7.5`, `D3.3` → `co_du_lieu = 0`,
  `diem_danh_gia` rỗng. Vì thế mẫu số là **80/83**, không phải 83 — card ghi rõ điều đó.
- `nguon_du_lieu`: **60 TU_DONG · 16 NHAP_STRUCTURED · 7 KHAO_SAT** = 83. Spec nói
  "60/83 = 72%, 23 nhập structured"; tôi tách 23 thành 16 nhập tay + 7 khảo sát cho
  khớp cả mẫu file import (có cột KHAO_SAT).
- `ban_ghi_hieu_luc` **luôn = true** — không phải bỏ sót: khoá upsert là
  (kỳ, tiêu chí, khoa) nên bản chấm lại **đè** bản cũ, hai bản không thể cùng tồn tại.

**Cách sinh điểm:** mỗi tiêu chí có một điểm nền bốc từ phân bố cố định
`1×1 · 2×8 · 3×22 · 4×34 · 5×18` (tổng 309, TB 3.72); sau mỗi quý **14 tiêu chí** được
nâng 1 mức. Không bốc ngẫu nhiên lại mỗi quý — nếu bốc lại thì điểm nhảy lung tung và
"xu hướng cải tiến" là ảo.

**Top 10 cần cải thiện (kỳ 2026-Q3):**

| Mã | Điểm | Tên tiêu chí |
|---|---:|---|
| A2.2 | 2 | Người bệnh được sử dụng buồng vệ sinh sạch sẽ và đầy đủ các phương tiện |
| A3.2 | 2 | Người bệnh được khám và điều trị trong khoa, phòng gọn gàng, ngăn nắp |
| A4.5 | 2 | Người bệnh có ý kiến phàn nàn… được tiếp nhận, phản hồi, giải quyết kịp thời |
| C6.1 | 2 | Hệ thống quản lý điều dưỡng được thiết lập đầy đủ và hoạt động hiệu quả |
| C9.5 | 2 | Thông tin thuốc, theo dõi và báo cáo phản ứng có hại của thuốc… |
| C9.6 | 2 | Hội đồng thuốc và điều trị được thiết lập và hoạt động hiệu quả |
| A2.1 | 3 | Người bệnh điều trị nội trú được nằm một người một giường |
| A2.5 | 3 | Người khuyết tật được tiếp cận đầy đủ với các khoa, phòng và dịch vụ |
| B3.1 | 3 | Bảo đảm chính sách tiền lương, chế độ đãi ngộ của nhân viên y tế |
| C1.2 | 3 | Bảo đảm an toàn điện và phòng cháy, chữa cháy |

⚠️ Tiêu chí nào **điểm thấp là do bốc ngẫu nhiên**, không mang ý nghĩa đánh giá thật
về bệnh viện. Chỉ cấu trúc (phân bố, xu hướng) là có chủ ý.

### 6b. `fact_giam_sat_nhiem_khuan` — 54 dòng = 9 cặp (chỉ tiêu × khoa) × 6 tháng

Khoa nào giám sát chỉ tiêu nào — **dùng mã khoa có thật trong `dim_phong_ban`**, không
bịa mã `ICU`/`HSTC` như mẫu file import của spec:

| Chỉ tiêu | Khoa giám sát |
|---|---|
| CLABSI | PB001 Cấp cứu · PB005 Tim mạch |
| CAUTI | PB001 Cấp cứu · PB007 Nội tổng hợp |
| VAP | PB001 Cấp cứu |
| SSI | PB002 Sản khoa · PB004 Ung bướu |
| HAI_CHUNG | TOAN_VIEN |
| VST | TOAN_VIEN |

**Tỷ lệ gộp theo tháng** (= Σtử / Σmẫu × hệ số):

| Chỉ tiêu | M02 | M03 | M04 | M05 | M06 | M07 | Ngưỡng | Chiều |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| CLABSI | 1.87 | 1.92 | 1.40 | 1.38 | 0.94 | **1.37** | 1.2 | thấp tốt |
| CAUTI | 2.85 | 2.40 | 2.22 | 2.00 | 1.88 | **1.85** | 2.0 | thấp tốt |
| VAP | 6.87 | 5.38 | 5.61 | 4.54 | 4.48 | **4.35** | 4.0 | thấp tốt |
| SSI | 2.37 | 2.26 | 1.92 | 1.94 | 1.73 | **1.20** | 2.0 | thấp tốt |
| HAI_CHUNG | 4.44 | 4.68 | 4.27 | 3.12 | 3.25 | **2.93** | 5.0 | thấp tốt |
| VST | 72.70 | 67.51 | 78.06 | 90.90 | 73.93 | **88.38** | 85.0 | **cao tốt** |

Số dòng **vượt ngưỡng** giảm dần: `M02:8 → M03:7 → M04:5 → M05:4 → M06:2 → M07:3`.

Chi tiết kỳ hiện hành **2026-M07** (9 dòng — đây là thứ `/hai/detail` trả về):

| Chỉ tiêu | Khoa | Tử | Mẫu | ty_le | Ngưỡng gửi kèm | Đạt | Điểm |
|---|---|---:|---:|---:|---|---|---:|
| CLABSI | PB001 | 2 | 1297 | 1.542 | 1.2 | ✗ | 3.0 |
| CLABSI | PB005 | 1 | 898 | 1.114 | 1.2 | ✓ | 4.0 |
| CAUTI | PB001 | 3 | 1457 | 2.059 | *(trống)* | ✗ | 3.0 |
| CAUTI | PB007 | 2 | 1251 | 1.599 | *(trống)* | ✓ | 4.0 |
| VAP | PB001 | 3 | 690 | 4.348 | 4.0 | ✗ | 3.0 |
| SSI | PB002 | 5 | 402 | 1.244 | 2.0 | ✓ | 4.5 |
| SSI | PB004 | 2 | 179 | 1.117 | 2.0 | ✓ | 4.5 |
| HAI_CHUNG | TOAN_VIEN | 12 | 4097 | 2.929 | 5.0 | ✓ | 4.5 |
| VST | TOAN_VIEN | 2045 | 2314 | 88.375 | 85.0 | ✓ | 4.0 |

**CAUTI cố ý để trống `nguong_ap_dung`** để nhánh "lùi về ngưỡng trong danh mục" có
dữ liệu chạy qua.

**HAI Rate trên card = 11 ca / 5.593 ngày × 1000 = 1.97** — chỉ gộp CLABSI + CAUTI +
VAP (nhóm THIET_BI/PHAU_THUAT **và** hệ số 1000). SSI bị loại bởi điều kiện hệ số vì
mẫu số của nó là *số ca phẫu thuật*, không phải ngày-nguy cơ.

> Ghi chú: `1.542` của CLABSI/PB001 và `1.114` của PB005 gộp lại ra **1.367**, không
> phải trung bình cộng `1.328`. Đó là bằng chứng tỷ lệ đang được gộp đúng cách.

### 6c. `fact_su_co_y_khoa` — 28 sự cố, 3 tháng

| Tháng | Số ca | Phân bố NC | Trạng thái RCA |
|---|---:|---|---|
| 2026-05 | 8 | NC0:4 NC1:2 NC2:2 | DONG:7 KPHUC:1 |
| 2026-06 | 8 | NC0:4 NC1:2 NC2:2 | DONG:5 KPHUC:3 |
| **2026-07** | **12** | **NC0:5 NC1:3 NC2:3 NC3:1** | DTRA:5 PTICH:2 KPHUC:3 DONG:2 |

- Phân loại: **13 Near-miss + 15 Sự cố** (đúng quy ước NC0 = Near-miss).
- Theo khoa: PB001:3 · PB002:4 · PB003:5 · PB004:2 · PB005:3 · PB006:4 · PB007:7.
- Hạn xử lý = mốc ghi nhận + **NC3: 7 ngày · NC2: 15 · NC1/NC0: 30**.
- Tháng neo có đủ **cả 4 mức NC và cả 4 trạng thái RCA** — dựng có chủ ý, để 4 card
  NC và cột trạng thái không bao giờ rỗng.
- Có **hồ sơ quá hạn chưa đóng** (SC-26-0020, NC3, hạn 13/07) để quy tắc tô màu quá
  hạn chạy được.
- Mô tả sự cố lấy từ **20 kịch bản có thật** trong báo cáo an toàn người bệnh, xoay
  vòng — nên **10/28 dòng dùng lại mô tả của dòng khác**. Chấp nhận được với bộ demo;
  muốn 28 mô tả khác nhau hoàn toàn thì phải viết thêm 8 kịch bản.

**Không có cột `ma_benh_nhan`** — spec cố ý không gắn sự cố với bệnh nhân cụ thể. Báo
cáo an toàn người bệnh là kênh phi trừng phạt; gắn định danh vào thì không ai dám báo.

---

## 7. Điều phải biết khi đối chiếu trên server

**Mã kỳ không tịnh tiến, mốc thời gian thì có.** `2026-Q3` là một chuỗi nên loader
không đụng tới; còn `time_ghi_nhan_su_co` dịch theo số ngày đã trôi kể từ 27/07/2026.

Hệ quả đã thấy khi deploy ngày 29/07 (dịch +2 ngày): một near-miss ghi ngày 29-30/06
trôi sang tháng 7, nên **card sự cố trên server hiện 13 (NC0:6) thay vì 12 (NC0:5)**
như bảng §6c. Đây là hành vi đúng — module neo theo *tháng mới nhất có dữ liệu*, không
theo `current_date`. Reset càng muộn thì lệch càng nhiều.

---

## 8. Tự kiểm — 4 lệnh

```bash
cd kafka-flink/hdos-serving

# 1. Cột CSV khớp khai báo silver
python tools/seed_build.py --check          # → "OK — 56 bảng khớp cột với silver."

# 2. 183 bất biến (43 cái là của M10, 63 của M06)
python tools/seed_check.py                  # → "TẤT CẢ BẤT BIẾN ĐỀU ĐẠT (183 kiểm)."

# 3. Sinh lại và so byte — phải ra ĐÚNG file cũ (rng tất định)
python tools/seed_build.py && git diff --stat hdos-serving/seed/

# 4. Đối chiếu từng con số trên Trino (19 câu, 6 câu cuối phải trả 0 dòng)
docker cp tools/verify_m10_trino.sql trino:/tmp/
docker exec -i trino trino --server localhost:8080 --catalog hdos_silver \
    --schema hdos_silver --timezone Asia/Ho_Chi_Minh -f /tmp/verify_m10_trino.sql
```

Sáu bất biến ở `§12` của file SQL **phải trả 0 dòng**; ra dòng nào là có lỗi thật:
`ty_le` lệch tử/mẫu · `phan_loai_su_co` lệch quy ước NC0 · khoá ngoại RCA treo · điểm
ngoài thang · hai khoá ghép bị trùng.

---

## 9. Ba điểm yếu tôi biết, chưa sửa

1. **VST dao động quá mạnh: 72.7 → 67.5 → 78.1 → 90.9 → 73.9 → 88.4.** Nhiễu ±18% áp
   thẳng lên tỷ lệ tuân thủ nên chuỗi trông như sai số đo chứ không như một chương
   trình vệ sinh tay đang cải thiện. Bốn chỉ tiêu nhiễm khuẩn còn lại có mẫu số lớn
   nên nhiễu bị pha loãng, riêng VST thì không. **Nên siết nhiễu của VST xuống ±3%.**
2. **10/28 mô tả sự cố bị dùng lại** (20 kịch bản cho 28 dòng).
3. **Điểm từng tiêu chí là ngẫu nhiên**, chỉ phân bố và xu hướng là có chủ ý — đừng
   đọc "A2.2 được 2 điểm" như một kết luận về bệnh viện.

Ba việc này đều sửa được trong bộ sinh rồi chạy lại `seed_build.py` + `seed_check.py`;
nói một tiếng là tôi làm.
