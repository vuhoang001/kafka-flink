# `seed/` — bộ dữ liệu mock cố định (CSV)

33 file CSV = 33 bảng của luồng ingest (24 dim + 9 fact, phủ M01 → M04). Đây là
**dữ liệu demo chuẩn** để dựng lại màn hình từ số không: sai ở đâu thì reset một
lệnh là về trạng thái đã biết, không cần chạy lại 4 bộ sinh mock rời rạc.

Bộ này **không thay đổi cấu trúc gì** của hệ thống: không thêm bảng, không thêm
endpoint, không thêm dependency. Nạp vào bằng đúng `POST /api/v1/ingest/<bảng>`
mà bên thứ ba vẫn dùng.

## Dùng

```bash
make seed-reset-dry     # xem sẽ xoá gì / nạp gì, KHÔNG đụng dữ liệu
make seed-reset         # xoá sạch 33 bảng silver rồi nạp lại từ CSV
```

Hoặc gọi trực tiếp để có thêm lựa chọn:

```bash
# từ host, trỏ vào API trên .60
python tools/seed_reset.py --base-url http://192.168.100.60:8000

python tools/seed_reset.py --only fact_kham_chua_benh   # chỉ một bảng
python tools/seed_reset.py --skip-wipe                  # chỉ nạp đè (upsert)
python tools/seed_reset.py --no-shift                   # giữ nguyên ngày trong CSV
python tools/seed_reset.py --purge-raw                  # xoá luôn NDJSON raw zone
```

## Hai quy ước phải biết trước khi sửa CSV

**1. Mốc neo `2026-07-27 12:00`, loader tự dịch về "bây giờ".** Mọi mốc thời
gian trong CSV nằm trong khoảng `[2026-06-28, 2026-08-01]`, và mọi việc còn **dở
dang** (đang chờ khám, đang mổ, chưa trả kết quả) nằm ngay trước `12:00` ngày neo.
Lúc reset, `seed_reset.py` tịnh tiến sao cho mốc neo = **thời điểm chạy**.

Hai bước nhảy khác nhau, cố ý:

| Loại cột | Dịch bao nhiêu | Vì sao |
|---|---|---|
| timestamp (`time_*`, `t_*`) | cả **ngày + giờ** | "chờ 42 phút" phải vẫn là 42 phút thật lúc reset — dịch theo ngày thôi thì ra số âm (đăng ký ở tương lai) hoặc vài trăm phút |
| ngày & khoá ngày (`ngay_day_du`, `ngay_key`, `date_key_*`) | chỉ **số ngày** | hạt ngày, cộng phần giờ vào là vô nghĩa |

Vì timestamp có thể qua nửa đêm còn cột ngày thì không, các khoá ngày có
timestamp tương ứng (`fact_ket_qua_xn`, `fact_cdha`, `fact_phau_thuat`) được
**suy lại từ timestamp đã dịch** nên luôn khớp. Phần ngày nhúng trong mã
(`SK20260727-0001`, `PT…`, `MAU…`, `PCD…`, `ACC…`, `PT…-01`) cũng được vá theo.

Cũng vì lý do đó, `fact_vat_tu_phau_thuat` **không có cột ngày**: ngày của dòng
vật tư lấy bằng join `ca_phau_thuat_id` sang `fact_phau_thuat`. Chép sẵn khoá ngày
xuống bảng con thì ca mổ vắt qua nửa đêm sẽ lệch một ngày so với cha — mà không
có lỗi nào báo.

Hai chỗ **không** dịch: `ngay_sinh` (dịch thì tuổi bệnh nhân trôi mỗi lần reset)
và các cột dẫn xuất của `dim_date` (`thu_trong_tuan`, `quy`, `is_cuoi_tuan`…) —
chúng được **tính lại** từ ngày mới.

Đã kiểm với reset lúc 06/09/13/17/22 giờ: số phút chờ luôn nằm trong 22–64', 4 ca
mổ đang chạy 60–149', không mốc nào rơi vào tương lai. Reset vào rạng sáng
(00:00–05:00) thì một phần khối "hôm nay" rơi sang ngày hôm trước — 57/66 lượt
thay vì 66; muốn tuyệt đối thì reset trong giờ hành chính. Muốn giữ nguyên ngày
giờ y như file thì `--no-shift`.

**2. Ô trống = NULL.** Loader đổi `""` thành `null` trước khi POST. Đây không
phải chi tiết vặt: cột `str | None` mà nhận chuỗi rỗng thì silver ghi `''` chứ
không phải `NULL`, và mọi điều kiện `IS NULL` sẽ sai — ca chưa phân công bác sĩ,
ca đang mổ (`time_ket_thuc_phau_thuat`), giường đang có người nằm
(`time_ket_thuc_nam`) đều nhận diện bằng NULL.

## Nội dung

| Nhóm | Bảng | Dòng |
|---|---|---|
| Danh mục M01 | `dim_phong_ban` 7 · `dim_benh_nhan` 50 · `dim_nhan_vien` 50 · 3 bảng trạng thái | 7–50 |
| Danh mục M02 | `dim_giuong_benh` 50 · `dim_date` 35 · `dim_loai_su_kien_giuong` · `dim_trang_thai_dt` | 2–50 |
| Danh mục M03 | `dim_nhom_xn` · `dim_xet_nghiem` 10 · `dim_nguong_critical` · CĐHA · `dim_trang_thai_cls` · `dim_time` 24 | 3–24 |
| Danh mục M04 | `dim_phong_mo` 8 · `dim_dich_vu` 8 · `dim_vat_tu` 20 · `dim_tai_bien` · `dim_tu_vong` · `dim_dvt` · trạng thái phòng mổ | 3–20 |
| Fact | `fact_kham_chua_benh` 1 695 · `fact_dieu_tri` 170 · `fact_giuong_thay_doi` 300 · `fact_giuong_hang_ngay_snapshot` 300 · `fact_ket_qua_xn` 1 745 · `fact_cdha` 512 · `fact_pacs_storage` 240 · `fact_phau_thuat` 1 655 · `fact_vat_tu_phau_thuat` 11 928 | ~18 500 |

Tổng ~18 900 dòng. Riêng `fact_vat_tu_phau_thuat` chiếm 2/3: nó mảnh vụn hơn hẳn
các fact khác (1 dòng = 1 loại vật tư trên 1 ca, 6–9 dòng mỗi ca × 1 655 ca).

### Trạng thái mà bộ seed cố tình dựng sẵn

Đây là những gì làm các màn hình "realtime" không rỗng — sửa CSV thì nhớ giữ:

- **66 lượt khám trong ngày neo**: 16 đang chờ (`trang_thai_kham_id=1`), 14 đang
  khám (2), 36 xong (3). Trong 16 ca đang chờ có **6 ca cấp cứu chưa phân công**
  (`is_ca_cap_cuu=true`, `is_phan_cong_KCB=false`, `ma_nhan_vien` rỗng) — nguồn
  của `/emergency-unassigned`.
- **40/50 giường đang có người nằm**: mỗi giường đúng **một** sự kiện còn mở
  (`time_ket_thuc_nam` rỗng), và `dim_giuong_benh.is_su_dung` khớp đúng tập đó —
  BOR của M02 đếm theo cách này, lệch là ra số sai.
- **4 ca mổ đang chạy** (`time_ket_thuc_phau_thuat` rỗng, phòng mổ trạng thái 3).
- **Vật tư khớp cách mổ**: mọi ca đều có dòng trong `fact_vat_tu_phau_thuat`, và
  vật tư là hệ quả của ca chứ không bốc ngẫu nhiên — ca nội soi có bộ nội soi +
  trocar, ca mổ mở có bộ mổ mở, thay van tim có van, thoát vị có lưới, ca có tai
  biến có thêm ống hút dịch. Sửa tay thì giữ luật đó, không thì widget kiểm kê ra
  cảnh "mổ mở dùng trocar". Mỗi vật tư **một dòng duy nhất** trong một ca (dùng
  nhiều lần thì cộng vào `so_luong`).
- **7 XN + 6 CĐHA chưa trả kết quả** → widget hàng chờ CLS có số.
- Tỷ lệ tai biến phẫu thuật ~2,4%: mã `0 = "Không"` nên **đếm `<> 0`**, không
  phải `IS NOT NULL` — mọi ca đều có giá trị ở cột này.

Danh mục (mã khoa `PB001`…, trạng thái khám 1/2/3, `TT_XN_*`/`TT_HA_*`, sự kiện
giường 1/2/3) giữ đúng quy ước của các bộ seed cũ trong `tools/`, nên không
widget nào phải sửa theo.

## Sinh lại CSV

```bash
python tools/seed_build.py            # ghi đè seed/*.csv (tất định theo --seed)
python tools/seed_build.py --check    # đối chiếu header với silver.TABLE_SPECS
```

`--check` cần pyarrow nên chạy trong container:
`docker exec hdos-serving python tools/seed_build.py --check`.

Sinh lại chỉ cần khi **đổi cấu trúc bảng** hoặc muốn bộ số khác. Sửa vài dòng dữ
liệu thì cứ sửa thẳng CSV — file mới là nguồn sự thật, `seed_build.py` chỉ là bộ
dựng ban đầu.

## Tự nhập dữ liệu thay cho bộ mock này

Muốn dựng một bộ dữ liệu **do mình gõ** (để test đúng nghiệp vụ mong muốn) thì
dùng `../seed-template/` — 33 file CSV chỉ có header, kèm từ điển trường và các
bất biến nghiệp vụ phải giữ. Sinh lại bộ mẫu: `python tools/seed_template.py`.
Nạp: `python tools/seed_reset.py --seed-dir seed-template [--no-shift]`.
