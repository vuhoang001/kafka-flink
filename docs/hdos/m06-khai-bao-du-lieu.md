# M06 — Khai báo dữ liệu đã sinh, để đối chiếu

> Lập 30/07/2026. Mục đích: **cho phép kiểm lại bộ seed M06 mà không cần đọc code.**
> Mọi con số dưới đây lấy trực tiếp từ `hdos-serving/seed/*.csv` sau khi sinh, không
> phải chép tay. Lệch so với tài liệu này ⇒ hoặc CSV đã bị sửa, hoặc bộ sinh đã đổi.

Bộ seed neo ở **2026-07-27**; khi nạp, loader tịnh tiến ngày/giờ về hôm nay nên các
mốc thời gian trên server sẽ lệch so với bảng này đúng bằng số ngày đã trôi.
`thang_key` của kế hoạch doanh thu **có** tịnh tiến (theo số tháng đi qua), còn
`time_key` của biểu đồ theo giờ **không** — xem §7.

---

## 1. Chín bảng đã thêm

| # | Bảng | Loại | Dòng | Cột | Khoá upsert |
|---|---|---|---:|---:|---|
| 1 | `dim_doi_tuong_thanh_toan` | dim | 4 | 3 | `doi_tuong_key` |
| 2 | `dim_dich_vu_vien_phi` | dim | 50 | 4 | `ma_dich_vu` |
| 3 | `dim_ma_benh_icd10` | dim | 20 | 2 | `ma_benh_ICD10` |
| 4 | `dim_trang_thai_hs_bhyt` | dim | 4 | 3 | `ma_trang_thai_BHYT` |
| 5 | `dim_dot_dieu_tri` | dim (SCD2) | 31 | 8 | **ghép** (`luot_dieu_tri_id`, `hieu_luc_tu`) |
| 6 | `fact_chi_dinh_dich_vu` | fact | 835 | 13 | `id_chi_dinh` |
| 7 | `fact_thu_ngan` | fact | 563 | 19 | `id_thu_ngan` |
| 8 | `fact_ra_soat_ho_so_bhyt` | fact | 56 | 21 | `ma_ho_so` |
| 9 | `fact_ke_hoach_doanh_thu` | fact | 35 | 3 | **ghép** (`thang_key`, `ma_phong_ban`) |

**Tổng 1.598 dòng.** Dùng lại 5 dim có sẵn: `dim_date`, `dim_time`, `dim_benh_nhan`,
`dim_phong_ban`, `dim_nhan_vien` — không tạo bản sao. `dim_nhan_vien` được **thêm 6
dòng** (NV051–NV056: 4 kế toán viện phí + 2 giám định BHYT); không có họ thì
`fact_thu_ngan.ma_nhan_vien` phải để trống hoặc mượn điều dưỡng, mà "điều dưỡng thu
tiền viện phí" là dữ liệu sai nhìn thấy được.

**Sáu khác biệt so với file spec, cần anh xác nhận lại:**

1. **Bỏ mọi khoá thay thế tự tăng** (`dich_vu_key`, `ma_benh_ICD10_id`,
   `trang_thai_id`) — như đã làm ở M07. Luồng ingest upsert theo khoá bên gửi mang
   sang; số tự tăng thì nạp lại lần hai ra dòng thứ hai. **Ngoại lệ có lý do:**
   `doi_tuong_key` giữ kiểu int vì bảng đó là danh mục ĐÓNG 4 dòng và không có cột
   mã nào khác — khoá duy nhất còn lại sẽ là `ten_doi_tuong`, tức đổi cách viết tên
   một lần là mọi fact treo khoá.
2. **Fact mang đúng TÊN KHOÁ CỦA DIM**, không mang tên `*_key` của spec
   (`ma_benh_nhan` thay `benh_nhan_key`, `ma_phong_ban` thay `khoa_key`…). Hệ thống
   đã có ba cặp khoá lệch tên và cặp nào cũng đã có người viết sai join một lần.
   Còn đúng một chỗ giữ tên riêng: `ma_benh_chinh` — ở đó "bệnh chính" là **vai
   trò**, đặt tên `ma_benh_ICD10` thì thêm bệnh kèm theo về sau là hết chỗ.
3. **`dot_dieu_tri_key` trên fact đổi thành `luot_dieu_tri_id`.**
   `dim_dot_dieu_tri` là SCD2 nên khoá của nó là khoá PHIÊN BẢN; trỏ fact vào một
   phiên bản thì phiếu thu bị đóng đinh vào đối tượng thanh toán tại lúc đó, và mọi
   câu hỏi "đối tượng hiện hành" phải đi vòng. Fact trỏ khoá BỀN của đợt điều trị —
   cũng chính là **chỗ nối M06 với nội trú M02**.
4. **Bốn fact đều được thêm khoá.** Spec không khai PK cho bảng nào; không có khoá
   thì upsert chỉ còn append và **nạp lại một lô là nhân đôi doanh thu**.
5. **Tên cột lấy theo bảng Fact của spec, không theo phần SQL của spec** — hai chỗ
   đặt hai tên cho cùng một thứ (`so_tien_de_nghi`→`bhxh_de_nghi_tt`,
   `ngay_xuat_xml`→`time_gui_ho_so`, `ngay_nhan_ket_qua`→`time_BHXH_tra_ket_qua`,
   `ly_do`→`loi_RPA` + `de_xuat`).
6. **`dim_dich_vu_vien_phi`, không phải `dim_dich_vu`.** Tên đó đã bị chiếm bởi danh
   mục dịch vụ **phẫu thuật** của M04; nạp đè lên nhau là mất danh mục mổ mà không
   có lỗi nào báo.

---

## 2. Điều khác hẳn M10: **tài chính SUY RA TỪ hoạt động**

M10 là dữ liệu phòng ban **nộp theo kỳ** — không suy ra được từ HIS, và chỗ duy
nhất nó nối với phần còn lại là mã khoa. M06 thì ngược lại: **mỗi đồng doanh thu
truy ngược được tới một lượt khám, một xét nghiệm, một ca mổ hay một ngày giường có
thật**. Chuỗi sinh dữ liệu:

```
50 hành trình bệnh nhân (M01–M04)
      │
      ├─► fact_chi_dinh_dich_vu   (chi phí phát sinh — 835 dòng)
      │        │
      │        └─► fact_thu_ngan  (thực thu — 563 dòng)
      │                 │
      │                 └─► fact_ke_hoach_doanh_thu (kế hoạch suy ngược từ thực thu)
      │
      └─► fact_ra_soat_ho_so_bhyt (hồ sơ BHYT của các đợt nội trú đã ra viện)
```

**Hệ quả phải nhớ: sửa bất kỳ thứ gì ở M01–M04 là doanh thu đổi theo.** Đó là chủ
ý — bộ seed mà doanh thu bịa rời khỏi hoạt động thì mọi bài đối chiếu "chỉ định vs
thanh toán" đều vô nghĩa.

**Chỉ định sinh ra từ đâu** (835 dòng):

| Nguồn | Dòng | Loại dịch vụ |
|---|---:|---|
| Mỗi lượt khám của `fact_kham_chua_benh` | 387 | Khám |
| Mỗi kết quả `fact_ket_qua_xn` + mỗi ca `fact_cdha` | 78 | CLS |
| Mỗi ca mổ (`fact_phau_thuat`, khử trùng lặp về cấp ca) | 46 | PTTT |
| 2 vật tư đầu của mỗi ca mổ | 92 | VT |
| Mỗi NGÀY NẰM của mỗi đợt nội trú | 154 | Giường |
| 3 dòng thuốc cho mỗi đợt nội trú | 78 | Thuốc |

Tổng chi phí phát sinh **774,6 triệu**; doanh thu thực thu cùng kỳ thấp hơn — chênh
lệch là phần chưa quyết toán, xem §4.

---

## 3. `dim_dich_vu_vien_phi` — 50 dịch vụ, dựng TỪ các danh mục đã có

| Loại | Số mã | Nguồn mã |
|---|---:|---|
| Khám | 2 | `DV_KHAM01` (thường) · `DV_KHAM02` (cấp cứu) |
| CLS | 17 | `DV_` + mã của `dim_xet_nghiem` (10) và `dim_dich_vu_cdha` (7) |
| PTTT | 8 | dùng thẳng `dim_dich_vu.ma_dv_phau_thuat` (M04) |
| Giường | 3 | `DV_GB_TH` / `DV_GB_DV` / `DV_GB_HS` theo loại giường |
| Thuốc | 8 | **dùng lại mã kho M07** (`T0001`, `T0007`, `T0015`…) |
| VT | 12 | **dùng lại mã kho M07** (toàn bộ 12 mã `VT04xx`) |

Không gõ lại một danh mục riêng: mã dịch vụ phải khớp đúng thứ M01/M03/M04 sinh ra,
nếu không thì "chỉ định" và "thu tiền" nói về hai bộ dịch vụ khác nhau. Nhóm Thuốc /
VT dùng lại mã kho đúng như `dim_vat_tu` của M04 đã làm — một mặt hàng một mã trên
cả ba module thì "thuốc bán ra" đối chiếu được với "thuốc xuất kho".

Giá theo khung viện phí hạng II thường gặp, **gán tay từng mã**, không bốc ngẫu
nhiên: giá bịa thì "Cấy máu 4.200.000đ" nằm ngay trên màn hình mà vẫn qua được mọi
bất biến máy kiểm.

---

## 4. `fact_thu_ngan` — 563 dòng, và vì sao doanh thu nghiêng về ngoại trú

| Loại phiếu | Dòng | Ghi nhận doanh thu |
|---|---:|---|
| Thu tiền | 535 | ✅ |
| Tạm ứng | 26 | ✗ (tiền GIỮ HỘ, một dòng cho mỗi đợt nội trú) |
| Hoàn ứng | 1 | ✗ |
| Miễn giảm | 1 | ✗ |

**ĐỢT NỘI TRÚ CÒN NẰM CHỈ CÓ TẠM ỨNG, KHÔNG CÓ DOANH THU** — đúng nghiệp vụ: viện
phí nội trú vào sổ tại thời điểm quyết toán ra viện. 26 đợt nội trú thì chỉ 5 đã ra
viện trước ngày neo, nên doanh thu của bộ seed nghiêng hẳn về ngoại trú. **Đó không
phải lỗi**, và nó là thứ làm cho `fact_chi_dinh_dich_vu` (774,6 tr chi phí) cao hơn
hẳn `fact_thu_ngan` (405,3 tr doanh thu tháng 7).

**Cơ cấu đối tượng thanh toán** (gắn cố định theo bệnh nhân, không bốc lại mỗi dòng):
BHYT 31 người · Viện phí 10 · Dịch vụ 6 · BH tư nhân 3.

**Chia tiền theo đối tượng** — ba cột `bhyt_tra` / `bncct` / `bntt` đều khác 0 ở ít
nhất một đối tượng, để không cột nào "luôn bằng 0" và không phân biệt được với
"chưa bao giờ được nạp":

| Đối tượng | BH trả | Cùng chi trả | Tự trả |
|---|---:|---:|---:|
| BHYT | 80% | 15% | 5% |
| BH tư nhân | 70% | 20% | 10% |
| Viện phí · Dịch vụ | 0% | 0% | 100% |

`bntt` tính bằng PHÉP TRỪ (`thanh_tien − bhyt_tra − bncct`), không nhân tỷ lệ thứ
ba: ba lần làm tròn độc lập thì tổng ba cột lệch tổng chung vài đồng, và bất biến
`thanh_tien = bhyt_tra + bncct + bntt` vỡ ở đúng những dòng không ai để ý.

### Doanh thu theo tháng và kế hoạch

| Tháng | Doanh thu thực | Kế hoạch | % KH |
|---|---:|---:|---:|
| 2026-04 | 1.350.000 | 476.000.000 | 0,3% |
| 2026-05 | 18.300.000 | 490.000.000 | 3,7% |
| 2026-06 | 80.372.000 | 506.000.000 | 15,9% |
| **2026-07** | **405.306.200** | **506.000.000** | **80,1%** |
| 2026-08 | *(chưa tới)* | 532.000.000 | — |

**CHỈ %KH CỦA THÁNG NEO LÀ CON SỐ NÓI ĐƯỢC ĐIỀU GÌ**, và đây là điểm yếu đã biết,
xem §8. Lịch sử của bộ seed mỏng dần về quá khứ (89 ngày lượt khám nhưng chỉ ~4
lượt/ngày, còn ngày neo có trọn 50 hành trình), nên nếu suy kế hoạch từ doanh thu
của chính từng tháng thì tháng 4 sẽ "đạt 400% kế hoạch". Kế hoạch là thứ Phòng TCKT
giao từ đầu năm theo năng lực bệnh viện, nên bộ sinh dựng **một đường kế hoạch
phẳng** từ doanh thu tháng neo (đã quy đổi đủ 31 ngày) chia hệ số 0,92.

**Doanh thu ngày neo 14.316.200đ / 85 dòng** → **87,7% kế hoạch ngày**
(kế hoạch tháng ÷ 31). Giờ cao điểm **11h**; khối thu tiền trải **6h → 11h** vì mọi
việc còn dở dang của bộ seed đều xảy ra ngay trước mốc neo 12:00.

---

## 5. `fact_ra_soat_ho_so_bhyt` — 56 hồ sơ, ba mốc lấp dần

Accumulating snapshot: một dòng đi qua **đối soát nội bộ → gửi BHXH → nhận kết
quả**, và trạng thái được suy theo TUỔI của hồ sơ (số ngày kể từ khi ra viện), không
bốc ngẫu nhiên — hồ sơ ra viện hôm qua mà đã "CHẤP NHẬN" là mâu thuẫn với chính mốc
thời gian của nó, và days-in-A/R tính ra số âm.

| Tuổi hồ sơ | Trạng thái | Số dòng |
|---|---|---:|
| ≤ 4 ngày | CHƯA GỬI | 6 |
| ≤ 14 ngày, hoặc chưa đủ thời gian BHXH trả lời | ĐANG XỬ LÝ | 19 |
| đã đủ thời gian | CHẤP NHẬN | 30 |
| cứ 25 hồ sơ một | TỪ CHỐI | 1 |

**Kết quả rà soát nội bộ (RPA):** 41 `OK` · 15 `Cần sửa`. `so_tien_rui_ro` **chỉ có
giá trị ở 15 hồ sơ Cần sửa** — đúng điều kiện spec ghi, và bất biến §11c của
`verify_m06_trino.sql` canh chính cặp đó.

**Ba hồ sơ được ÉP đối soát đúng ngày neo với lỗi RPA**, tổng rủi ro **7.827.000đ**
trên 2 khoa. Không ép thì card "Sai lệch RPA phát hiện" ra 0 và trông như hỏng.

**Bảy kịch bản lỗi RPA** (sai mã ICD · vượt định mức CLS · ngày giường nhiều hơn
thực tế · thuốc ngoài danh mục · dịch vụ trùng ngày · thiếu chữ ký hội chẩn · sai
mức hưởng thẻ), mỗi kịch bản kèm **đề xuất xử lý**: một cảnh báo không kèm hành
động thì mỗi kế toán tra ra một cách xử lý khác nhau.

### Ba chỉ số chu kỳ doanh thu ra bao nhiêu

| Chỉ số | Tháng neo | Mục tiêu spec | Mẫu số |
|---|---:|---|---|
| Clean Claim Rate | **100,0%** | ≥ 95% ✅ | 19 hồ sơ ĐÃ GỬI trong tháng |
| Denial Rate | **7,1%** | < 5% ❌ | 14 hồ sơ ĐÃ CÓ KẾT QUẢ trong tháng |
| Days in A/R | **24,0 ngày** | ≤ 45 ✅ | cùng 14 hồ sơ đó, lâu nhất 38 ngày |

⚠️ **Denial rate 7,1% ở trạng thái ĐỎ là có chủ ý, không phải dữ liệu hỏng.** Tháng
neo chỉ có 14 hồ sơ đã có kết quả, nên **một** hồ sơ bị từ chối đã là 7,1% — muốn
xuống dưới 5% thì tháng đó phải có ≥ 21 hồ sơ được BHXH trả lời. Để 0 hồ sơ bị từ
chối thì card luôn xanh và không phân biệt được "không có hồ sơ nào bị từ chối" với
"câu đếm hỏng". Trên toàn bộ 31 hồ sơ đã có kết quả thì tỷ lệ là **3,2%** — dưới
ngưỡng. Nhãn của card ghi rõ mẫu số ("1/14 hồ sơ đã có kết quả") để người đọc thấy
ngay vì sao con số nhạy như vậy.

**HAI MẪU SỐ KHÁC NHAU, đừng gộp:** clean claim tính trên hồ sơ ĐÃ GỬI (đo chất
lượng nhập liệu nội bộ, biết ngay lúc gửi), denial + A/R tính trên hồ sơ ĐÃ CÓ KẾT
QUẢ (chỉ BHXH mới từ chối được). Lấy chung một mẫu số là chỗ làm denial rate "cải
thiện" mỗi khi nộp thêm hồ sơ mới.

---

## 6. `dim_dot_dieu_tri` — 26 đợt → 31 phiên bản SCD2

Cứ 5 đợt có 1 đợt **đổi đối tượng thanh toán giữa chừng** (BHYT ↔ Viện phí, sau 2
ngày nằm viện) → 5 đợt có 2 phiên bản, 21 đợt có 1. Bảng chỉ toàn `is_current = 1`
thì không kiểm được là truy vấn có lọc phiên bản hiệu lực hay chỉ tình cờ đúng.

Bất biến được canh (§11e của file SQL, và `seed_check.py`): mỗi đợt đúng **một**
phiên bản `is_current`; phiên bản cuối để `hieu_luc_den` rỗng, các phiên bản trước
phải có; hai phiên bản kề nhau **không hở, không chồng** (`hieu_luc_den` của bản
trước = `hieu_luc_tu` của bản sau).

---

## 7. Điều phải biết khi đối chiếu trên server

**`thang_key` CÓ tịnh tiến, `time_key` thì KHÔNG.**

- `fact_ke_hoach_doanh_thu.thang_key` (YYYYMM) được dịch theo **số THÁNG mà mốc neo
  đi qua**, không phải `days // 30` — dịch 5 ngày từ 27/07 là sang tháng 8, còn dịch
  5 ngày từ 10/07 thì không. Không dịch thì kế hoạch vẫn ghi tháng 7 trong khi doanh
  thu đã trôi sang tháng 8, và card "% kế hoạch" chia cho một mẫu số không tồn tại.
- `time_key` (khung giờ) **không dịch**. Hệ quả: reset lúc 23h thì mốc timestamp của
  M01 dịch sang buổi tối, còn biểu đồ doanh thu theo giờ của M06 vẫn giữ khối 6h–11h.
  Đây là đánh đổi có chủ ý — dịch giờ thì phải xử lý cả chuyện qua nửa đêm (giờ 23 +
  2h phải kéo `date_key` sang ngày sau), và cái giá đó lớn hơn lợi ích.

**Mã chỉ định / mã phiếu thu nhúng ngày** (`CD20260727-00012`, `TN20260727-00553`)
được vá cùng nhịp với `date_key` — không vá thì mã nói một ngày, cột ngày nói một
ngày khác, và người đi tra lỗi tin vào mã.

**Card doanh thu của M06 và tile doanh thu của Executive Dashboard CÓ THỂ nói khác
nhau, một cách có chủ ý.** Dashboard neo theo `current_date` (tile chỉ có chữ "hôm
nay", không có chỗ ghi mốc nên số cũ hiện ra sẽ là nói dối); M06 neo theo **ngày mới
nhất có phiếu thu** và luôn kèm nhãn ngày trong `trend`. Ngày nào ingest chưa chạy,
dashboard hiện 0 còn M06 hiện số của ngày gần nhất.

---

## 8. Tự kiểm — 4 lệnh

```bash
cd kafka-flink/hdos-serving

# 1. Cột CSV khớp khai báo silver
python tools/seed_build.py --check          # → "OK — 56 bảng khớp cột với silver."

# 2. 183 bất biến (63 cái là của M06)
python tools/seed_check.py                  # → "TẤT CẢ BẤT BIẾN ĐỀU ĐẠT (217 kiểm)."

# 3. Hợp đồng ingest với bên dựng DAG còn nguyên
python tools/check_ingest_contract.py       # → "HỢP ĐỒNG NGUYÊN VẸN" (56 bảng)

# 4. Đối chiếu từng con số trên Trino (20 câu, 6 câu cuối phải trả 0 dòng)
docker cp tools/verify_m06_trino.sql trino:/tmp/
docker exec -i trino trino --server localhost:8080 --catalog hdos_silver \
    --schema hdos_silver --timezone Asia/Ho_Chi_Minh -f /tmp/verify_m06_trino.sql
```

Sáu bất biến ở `§11` của file SQL **phải trả 0 dòng**; ra dòng nào là có lỗi thật:
năm cột tiền không cộng đúng · `la_doanh_thu` lệch `loai_phieu` · tiền rủi ro ở hồ
sơ đã rà soát sạch · mốc thời gian lệch trạng thái hồ sơ · đợt điều trị không đúng
một phiên bản hiện hành · khoá ngoại treo / khoá ghép trùng.

---

## 9. Bốn điểm yếu tôi biết, chưa sửa

1. **%KH của ba tháng trước gần như vô nghĩa** (0,3% · 3,7% · 15,9%). Nguyên nhân là
   lịch sử của bộ seed mỏng dần về quá khứ, không phải kế hoạch sai — xem §4. Chữa
   được bằng cách kéo dày lịch sử lượt khám/ca mổ, nhưng việc đó đụng vào M01–M04 và
   làm đổi trắng gần hết bộ CSV, nên để riêng một đợt.
2. **Denial rate tháng neo 7,1%, trên ngưỡng 5%** vì mẫu số chỉ 14 hồ sơ — xem §5.
   Chữa bằng cách kéo `SO_HO_SO_BHYT` lên ~90 để mỗi tháng có ≥ 25 hồ sơ có kết quả.
3. **Chỉ 1 phiếu Hoàn ứng và 1 phiếu Miễn giảm.** Đủ để nhánh "loại khỏi doanh thu"
   có dữ liệu chạy, nhưng chưa đủ để thấy dáng phân bố. Sửa được bằng vài dòng trong
   `gen_tai_chinh`.
4. **`fact_chi_dinh_dich_vu` chưa endpoint nào đọc.** Đúng như spec ghi ("để lại để
   phân tích Giá thành"), nhưng nghĩa là 835 dòng đang được nạp mà không có màn hình
   nào canh chúng — sai ở đó sẽ chỉ lộ ra khi DRG/Profitability được mở.

Bốn việc này đều sửa được trong bộ sinh rồi chạy lại `seed_build.py` +
`seed_check.py`; nói một tiếng là tôi làm.
