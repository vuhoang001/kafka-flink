# HDOS — Spec chi tiết Dimensions & Facts (cột thật từ HIS)

> Spec build-ready: mỗi dim/fact có **nguồn, grain, khóa tự nhiên, danh sách cột** đã
> rút gọn từ cột thật của Postgres `cloud_testsnbn_0604`. Dùng để code Silver/Gold.
> Marts + ánh xạ 21 module xem `dimensional-model.md`.
>
> Quy ước: cột ghi dạng `nguồn_col → đích_col` (đổi tên) hoặc `col` (giữ nguyên).
> Tiền = float trong HIS → **cast numeric ở Silver** (mọi cột `dongia/tong*/gia*`).

---

## PHẦN A — DIMENSIONS

### dim_date  *(sinh, không từ bảng)*
- **Grain**: 1 ngày. **Khóa**: `date_key` (yyyymmdd int).
- Cột: `date_key, full_date, year, quarter, month, month_name, week, day, day_of_week, is_weekend, is_holiday`.
- Sinh từ `min/max` của `servicedatadate` / `invoicedate` / `patientrecorddate`.

### dim_time  *(sinh)*
- **Grain**: 1 phút trong ngày (1440 dòng). **Khóa**: `minute_key` (0–1439).
- Cột: `minute_key, hour, minute, hour_band` (sáng/chiều/tối/đêm). Cho báo cáo theo giờ.

### dim_patient
- **Nguồn**: `tb_patientrecord` (+ `tb_patientrecord_identity` cho nhân khẩu). **Dòng**: 38.734.
- **Grain**: 1 **người** (không phải lượt khám). **Khóa tự nhiên**: `patientid`.
- **BẪY**: `patientrecordid` = 1 lượt khám → KHÔNG dùng làm khóa người. Gom về `patientid`.
- Cột: `patientid, ho_ten, ngaysinh, dm_gioitinhid → gioitinh, dm_dantocid → dantoc,
  diachi, tinh/huyen/xa, dm_nghenghiepid`. (Nhân khẩu nằm ở `tb_patientrecord_identity`.)

### dim_department
- **Nguồn**: `tb_department`. **Dòng**: 37. **Khóa**: `departmentid`.
- Cột: `departmentid, departmentcode, departmentname, dm_departmenttypeid → loai_khoa,
  dm_khoilamsangid → khoi_lam_sang, sogiuongthucke → so_giuong, userid_truongkhoa`.

### dim_room  *(từ FK roomid)*
- **Nguồn**: bảng phòng (join qua `roomid`). **Khóa**: `roomid`.
- Cột: `roomid, roomcode, roomname, departmentid` (thuộc khoa nào).

### dim_staff
- **Nguồn**: `tb_nhanvien`. **Dòng**: 731. **Khóa**: `nhanvienid` (= `userid` trong các fact).
- **BẪY PII — TUYỆT ĐỐI KHÔNG bê sang warehouse**: `nhanvienpassword`,
  `nhanvienpassword_sha256`, `hsm_password`, `bhxh_password`, `cmnd_number`,
  `sodinhdanhcanhan`, `taikhoannganhang`, `donthuocquocgia_matkhau/token`, `imagedata*`.
- Cột an toàn: `nhanvienid, nhanviencode, nhanvienname → ho_ten, nhanvienchucvu → chuc_vu,
  dm_nhanvientypeid → loai_nhan_vien, khoachucnangid → khoa, dm_gioitinhid, isdanglamviec`.

### dim_service
- **Nguồn**: `tb_dm_05_danhmucdichvu`. **Dòng**: 4.473. **Khóa**: `dm_05_danhmucdichvuid`.
- Cột: `dm_05_danhmucdichvuid → serviceid, ma_dich_vu → ma_bhyt, ten_dich_vu → ten_dich_vu,
  dm_05_danhmucdichvugroupid → nhom_dich_vu_id, don_gia, gia_thanh_toan, ma_cskcb`.
- Cuộn nhóm qua `tb_dm_05_danhmucdichvugroup`.

### dim_medicine
- **Nguồn**: `tb_dm_03_danhmucthuoc`. **Dòng**: 632. **Khóa**: `dm_03_danhmucthuocid`.
- Cột: `dm_03_danhmucthuocid → medicineid, ma_thuoc, ten_thuoc, ten_hoat_chat → hoat_chat,
  don_vi_tinh, ham_luong, duong_dung, don_gia, don_gia_bh → don_gia_bhyt, nha_sx, nuoc_sx,
  dm_03_danhmucthuocgroupid → nhom_thuoc_id`.

### dim_material
- **Nguồn**: `tb_dm_04_danhmucvattu`. **Dòng**: 85. **Khóa**: `dm_04_danhmucvattuid`.
- Cột: `dm_04_danhmucvattuid → materialid, ma_vat_tu, ten_vat_tu, nhom_vat_tu, don_vi_tinh,
  don_gia, don_gia_bh, tyle_tt_bh → tyle_bhyt, hang_sx, nuoc_sx`.

### dim_equipment
- **Nguồn**: `tb_dm_06_danhmucmayte`. **Dòng**: 1.028. **Khóa**: `dm_06_danhmucmayyteid`.
- Cột: `dm_06_danhmucmayyteid → equipmentid, ten_tb → ten_thiet_bi, ky_hieu, ma_may,
  congty_sx, nuoc_sx, nam_sx, nam_sd → nam_su_dung, hd_tu, hd_den`.

### dim_service_object  *(chiều vàng của tài chính)*
- **Nguồn**: `tb_dm_serviceobject`. **Dòng**: 10. **Khóa**: `dm_serviceobjectid`.
- Cột: `dm_serviceobjectid, dm_serviceobjectname → ten_doi_tuong` (BHYT / viện phí / dịch
  vụ / miễn phí...), `vat`. Mọi mart tài chính slice theo chiều này.

### dim_billaccount_group
- **Nguồn**: `tb_dm_billaccount_group`. **Dòng**: 27. **Khóa**: `dm_billaccount_groupid`.
- Cột: `dm_billaccount_groupid, dm_billaccount_groupcode, dm_billaccount_groupname → ten_nhom_tk`.

### dim_diagnosis
- **Nguồn**: `tb_dm_icd10` (+ `tb_dm_icd9`). **Dòng**: 12.249. **Khóa**: `dm_icd10code`.
- Cột: `dm_icd10code → icd10, dm_icd10name → ten_benh, dm_icd10name_en, dm_icd10chapter →
  chuong, dm_icd10group → nhom, ma_drg, dm_icd10_benhungthu → is_ung_thu`.
- Fact join qua các cột `chandoan_icd10` / `chandoan_in_icd10`.

### dim_patient_type
- **Nguồn**: `dm_patientrecordtype` / `dm_medicalrecordtype` (FK). **Khóa**: typeid.
- Cột: `typeid, ten_loai` (nội trú / ngoại trú / cấp cứu / khám bệnh).

### dim_hospital  *(cho M21 — LỌC trước khi dùng)*
- **Nguồn**: `tb_dm_benhvien`. **Dòng**: 13.203. **Khóa**: `benhvienid`.
- **BẪY**: đây là danh bạ BV toàn quốc (dùng cho tuyến/chuyển viện), KHÔNG phải các cơ sở
  của bạn. Lọc theo `hospitalunitid` thực tế trước khi làm dim đa cơ sở.

---

## PHẦN B — FACTS

### fact_service_order  *(fact trung tâm — giàu nhất)*
- **Nguồn**: `tb_servicedata`. **Dòng**: 2.713.588 → **BẮT BUỘC CDC/incremental**.
- **Grain**: 1 **chỉ định dịch vụ** cho 1 bệnh nhân (vừa lâm sàng vừa viện phí).
- **Khóa**: `servicedataid`.
- FK dim: `patientrecordid, medicalrecordid, serviceid, dm_serviceobjectid, departmentid,
  roomid, userid, dm_billaccount_groupid, dm_servicegroupid, equipmentid, instrumentid`.
- Thời gian: `servicedatadate` (chỉ định), `servicedatausedate`, `do_servicedatadate`
  (thực hiện), `validated_date`, `end_date` → tính TAT.
- Measures (cast numeric): `soluong, dongia, miengiam, tongchiphi, tongbhyt, tongbenhnhan,
  tongnguonkhac, tongdathu, giabhyt, giavienphi, giadichvu, thanh_tien`.
- Trạng thái: `dm_servicedatastatusid`. Cờ: `isphauthuat?` (không — xem PTTT riêng).
- **Ghi chú**: bảng này bao trùm cả billing → có thể thay `tb_serviceinvoice` cho nhiều
  báo cáo. Nhưng để đúng grain hóa đơn, vẫn nên có fact_service_invoice riêng (dưới).

### fact_service_invoice  *(grain hóa đơn)*
- **Nguồn**: `tb_serviceinvoice`. **Dòng**: 427.416.
- **Grain**: 1 **dòng dịch vụ trên 1 hóa đơn**. **Khóa**: `serviceinvoiceid`.
- FK dim: `patientrecordid, serviceid, invoiceid, departmentid, roomid, userid,
  dm_serviceobjectid, dm_billaccount_groupid, medicalrecordid, servicedataid`.
- Thời gian: `invoicedate`.
- Measures (cast numeric): `soluong, dongia, miengiam, sotiendathu, sotiendathu_vat0,
  sotiendathu_vat5, sotiendathu_bhyt, sotiencanthu, tongchiphi, tongbhyt, tongdathu`.
- Cờ: `huyphieu_status` (phiếu huỷ), `isngoaigio`.

### fact_patient_visit  *(header lượt khám)*
- **Nguồn**: `tb_patientrecord`. **Dòng**: 38.734.
- **Grain**: 1 **lượt khám/đăng ký**. **Khóa**: `patientrecordid`.
- FK dim: `patientid, dm_patientrecordtypeid, noichuyendenid` (nơi chuyển đến).
- Thời gian: `patientrecorddate`.
- Measures (cast numeric): `tongchiphi, tongchiphi_vp, tongchiphi_bh, tongbhyt,
  tongbenhnhan, tongnguonkhac, tongdathu_dongchitrabh`.
- Degenerate: `tuyen_benh_vien, chi_tra_trai_tuyen`, các cờ `noi_tru_*/ngoai_tru_*`.
- **BẪY grain**: `tongchiphi` ở đây = tổng của các line. Đừng cộng với fact line.

### fact_medical_record  *(đợt điều trị / bệnh án nội trú)*
- **Nguồn**: `tb_medicalrecord`. **Dòng**: 56.144.
- **Grain**: 1 **đợt điều trị**. **Khóa**: `medicalrecordid`.
- FK dim: `patientrecordid, departmentid_in, departmentid, roomid, bedid, userid_dieutri,
  chandoan_in_icd10, chandoan_icd10` (chẩn đoán vào/ra).
- Thời gian: `medicalrecorddate_in`, `medicalrecorddate_out` → **số ngày nằm (LOS)**.
- Đo/cờ: `dm_ketquadieutriid` (kết quả điều trị), `dm_hinhthucravienid`, `isphauthuat,
  isthuthuat, istaibien, isbienchung` (biến chứng/tai biến).

### fact_lab_result  *(kết quả xét nghiệm)*
- **Nguồn**: `tb_instrumentresultdata`. **Dòng**: 1.421.856 → **CDC**.
- **Grain**: 1 **chỉ số xét nghiệm** (1 test trong 1 mẫu). **Khóa**: `instrumentresultdataid`.
- FK dim: `servicedataid` (nối về chỉ định), `instrumentid` (máy).
- **BẪY dữ liệu thật**: `createdate` là TEXT và NULL 100%; `testdate` rác `0001-01-01`
  ở 99.9% dòng. → Ngày của fact lấy từ **servicedata.servicedatadate** (join
  `servicedataid`, khớp ~73%); TAT chỉ tính được ở số ít dòng có `testdate` sạch.
- Đo: `testvalue, testunit, testrange` (khoảng tham chiếu), `testcode, testname`.
- Cờ bất thường: suy từ `testvalue` vs `testrange` (ngoài khoảng = abnormal/critical).

### fact_imaging_order  *(chẩn đoán hình ảnh)*
- **Nguồn**: `tb_servicedata_cdha`. **Dòng**: 60.497.
- **Grain**: 1 **ca CĐHA**. **Khóa**: `servicedata_cdhaid`.
- FK dim: `patientrecordid, medicalrecordid, servicedataid, equipmentid,
  userid_nguoithuchien, userid_nguoitraketqua`.
- Thời gian: `ngaynhap, ngaythuchien, ngaytraketqua` → thời gian trả kết quả.
- **BẪY dữ liệu thật**: `ngaynhap` = ngày **nhập liệu** (sau `ngaythuchien` ở 100% ca)
  → TAT đúng = `ngaytraketqua - ngaythuchien`. 6 dòng `ngaythuchien = 0001-01-01` → NULL ở Silver.

### fact_surgery  *(phẫu thuật & thủ thuật)*
- **Nguồn**: `tb_servicedata_pttt`. **Dòng**: 62.458.
- **Grain**: 1 **ca PTTT**. **Khóa**: `servicedata_ptttid`.
- FK dim: `patientrecordid, medicalrecordid, serviceid, departmentid, roomid` (+ `_gmhs`
  gây mê hồi sức), `userid_phauthuatvien_1/2, userid_bacsigayme` (kíp mổ),
  `chandoan_truoc_phauthuat_icd10, chandoan_sau_phauthuat_icd10`.
- Thời gian: `ngaypttt, ngaypttt_end` → **thời lượng ca mổ**.
- Phân loại: `dm_pttt_loaiid, dm_pttt_phuongphapid, dm_pttt_taibienid` (tai biến),
  `dm_pttt_tuvongid` (tử vong).

### fact_bed_stay  *(sử dụng giường nội trú)*
- **Nguồn**: `tb_servicedata_bed`. **Dòng**: 58.810.
- **Grain**: 1 **lượt nằm giường**. **Khóa**: `servicedata_bedid`.
- FK dim: `patientrecordid, medicalrecordid, departmentid, roomid, bedid, userid_dieutri`.
- Thời gian: `ngayvao, ngayra` → **số ngày giường**. `soluongnamghep` (nằm ghép).

### fact_medicine_dispense  *(cấp phát thuốc)*
- **Nguồn**: `tb_medicinedata`. **Dòng**: 841.286 → **CDC**.
- **Grain**: 1 **dòng cấp phát thuốc**. **Khóa**: `medicinedataid`.
- FK dim: `medicineid, medicinebillid, servicedataid, medicinestoreid, departmentid?`.
- Thời gian: `medicine_export_date, medicinengaynhap`.
- Đo (cast numeric): `soluong, medicine_gia, medicine_gia_ban, giabhyt, giavienphi,
  giadichvu, miengiam`. Liều: `thuoc_duongdung, thuoc_luongdung, thuoc_landung`.

### fact_medicine_bill  *(hóa đơn thuốc/vật tư)*
- **Nguồn**: `tb_medicinebill`. **Dòng**: 300.893.
- **Grain**: 1 **phiếu thuốc** (header). **Khóa**: `medicinebillid`.
- FK dim: `patientrecordid, userid_bacsi, departmentid, roomid, medicine_nhacungcapid,
  chandoan_icd10, medicalrecordid`.
- Thời gian: `medicinebilldate, medicinebillusedate`.
- Measures (cast numeric): `tongchiphi, tongdathu, tongmiengiam, tongtienhoadon,
  tongtiendachi, chietkhau`.

### fact_inventory_snapshot  *(tồn kho — snapshot, KHÁC grain giao dịch)*
- **Nguồn**: `tb_medicinestore` (+ `tb_medicinedata_kiemke`). **Dòng**: 4.015.
- **Grain**: **tồn kho 1 thuốc tại 1 kho/thời điểm** (periodic snapshot). **Khóa**:
  `medicinestoreid`.
- FK dim: `medicineid, departmentid, roomid`.
- Đo: `soluongdauky, soluongtonkho, soluongduyetxuat, soluongluutru`.
- **BẪY**: snapshot ≠ transaction → đừng trộn với fact cấp phát; cần cột ngày snapshot.

### fact_staff_activity  *(hoạt động nhân viên)*
- **Nguồn**: `tb_nhanvienactivity`. **Dòng**: 226.161.
- **Grain**: 1 **hoạt động**. **Khóa**: `nhanvienactivityid`.
- FK dim: `nhanvienid, servicedataid, treatmentid, activitytypeid`.
- Thời gian: `begintime, endtime` → thời lượng.

### fact_einvoice  *(hóa đơn điện tử — header)*
- **Nguồn**: `tb_invoice`. **Dòng**: 87.762.
- **Grain**: 1 **hóa đơn** (header, gom nhiều line ở fact_service_invoice). **Khóa**: `invoiceid`.
- FK dim: `patientrecordid, userid, departmentid, roomid, medicalrecordid,
  dm_invoice_typeid, dm_patientrecordtypeid`.
- Thời gian: `invoicedate, hoadondientu_ngaytao`.
- Đo/cờ: `sotienphieu, sotienmiengiam, vat`, `huyphieu_status, isdataohoadondientuok`
  (đã phát hành HĐĐT?), `hoadondientu_sohoadon`.

---

## PHẦN C — Nhắc nhanh khi build (chi tiết ở dimensional-model.md §4)

1. **Tiền float → cast numeric/round** ở Silver (mọi cột `dongia/gia*/tong*/sotien*`).
2. **`patientrecordid` (lượt) ≠ `patientid` (người)** — đếm người `distinct patientid`.
3. **Đừng cộng chồng grain** `tongchiphi` (bệnh án / lượt khám / line).
4. **PII trong `tb_nhanvien`** — loại hết cột password/token/cmnd/bank khi làm dim_staff.
5. **Bảng > 500k dòng đi CDC**: `tb_servicedata` (2.7M), `tb_instrumentresultdata` (1.4M),
   `tb_medicinedata` (841k), `tb_treatment` (770k). Full-load là tự sát.
6. **`tb_servicedata` bao trùm billing** — cân nhắc nó là fact chính, `tb_serviceinvoice`
   chỉ là lát cắt hóa đơn.
