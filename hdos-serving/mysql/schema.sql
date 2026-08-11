-- SINH TỰ ĐỘNG bởi tools/mysql_load.py --emit-ddl. ĐỪNG SỬA TAY.
-- Nguồn sự thật: app/modules/ingest/silver.py TABLE_SPECS + tools/seed_build.py COLUMNS.
-- Sửa schema = sửa TABLE_SPECS rồi chạy lại `make mysql-ddl`.
-- 63 bảng, dim trước fact (đúng thứ tự nạp của seed_reset.py).
CREATE TABLE IF NOT EXISTS `dim_phong_ban` (
  `ma_phong_ban` VARCHAR(64) NOT NULL,
  `ten_phong_ban` VARCHAR(512),
  `loai_phong_ban` VARCHAR(512),
  `so_giuong` INT,
  PRIMARY KEY (`ma_phong_ban`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_benh_nhan` (
  `ma_benh_nhan` VARCHAR(64) NOT NULL,
  `ten_benh_nhan` VARCHAR(512),
  `gioi_tinh` VARCHAR(512),
  `ngay_sinh` DATE,
  `dia_chi` VARCHAR(512),
  `so_dien_thoai` VARCHAR(512),
  `so_bhyt` VARCHAR(512),
  PRIMARY KEY (`ma_benh_nhan`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_nhan_vien` (
  `ma_nhan_vien` VARCHAR(64) NOT NULL,
  `ten_nhan_vien` VARCHAR(512),
  `vai_tro` VARCHAR(512),
  `khoa` VARCHAR(512),
  `ma_khoa` VARCHAR(512),
  `gioi_tinh` VARCHAR(512),
  PRIMARY KEY (`ma_nhan_vien`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_xn` (
  `trang_thai_xn_id` INT NOT NULL,
  `trang_thai_xn_desc` VARCHAR(512),
  PRIMARY KEY (`trang_thai_xn_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_tt_thanh_toan` (
  `ma_tt_thanh_toan` INT NOT NULL,
  `ma_thanh_toan_decs` VARCHAR(512),
  PRIMARY KEY (`ma_tt_thanh_toan`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_kham` (
  `trang_thai_kham_id` INT NOT NULL,
  `trang_thai_kham_desc` VARCHAR(512),
  PRIMARY KEY (`trang_thai_kham_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_giuong_benh` (
  `ma_giuong_benh` VARCHAR(64) NOT NULL,
  `ma_buong` VARCHAR(512),
  `loai_giuong` VARCHAR(512),
  `is_su_dung` TINYINT(1),
  PRIMARY KEY (`ma_giuong_benh`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_date` (
  `ngay_key` INT NOT NULL,
  `ngay_day_du` DATE,
  `ngay` INT,
  `thang` INT,
  `quy` INT,
  `nam` INT,
  `thu_trong_tuan` VARCHAR(512),
  `is_cuoi_tuan` TINYINT(1),
  `is_ngay_le` TINYINT(1),
  PRIMARY KEY (`ngay_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_loai_su_kien_giuong` (
  `loai_su_kien_giuong_id` INT NOT NULL,
  `ten_loai_su_kien_giuong` VARCHAR(512),
  PRIMARY KEY (`loai_su_kien_giuong_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_dt` (
  `trang_thai_dt_id` INT NOT NULL,
  `ten_trang_thai_dt` VARCHAR(512),
  PRIMARY KEY (`trang_thai_dt_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_nhom_xn` (
  `ma_nhom_xn` VARCHAR(64) NOT NULL,
  `ten_nhom_xn` VARCHAR(512),
  `tat_tieu_chuan_phut` INT,
  PRIMARY KEY (`ma_nhom_xn`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_xet_nghiem` (
  `ma_dv_xn` VARCHAR(64) NOT NULL,
  `ten_xn` VARCHAR(512),
  `ma_nhom_xn` VARCHAR(512),
  `don_vi` VARCHAR(512),
  `ref_low` DOUBLE,
  `ref_high` DOUBLE,
  PRIMARY KEY (`ma_dv_xn`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_nguong_critical` (
  `ma_xn` VARCHAR(64) NOT NULL,
  `critical_low` DOUBLE,
  `critical_high` DOUBLE,
  `don_vi` VARCHAR(512),
  PRIMARY KEY (`ma_xn`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_nhom_dv_cdha` (
  `ma_nhom_dv_cdha` VARCHAR(64) NOT NULL,
  `ten_nhom_dv_cdha` VARCHAR(512),
  PRIMARY KEY (`ma_nhom_dv_cdha`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_dich_vu_cdha` (
  `ma_dv_cdha` VARCHAR(64) NOT NULL,
  `ten_dv_cdha` VARCHAR(512),
  `ma_modality` VARCHAR(512),
  `tat_tieu_chuan_phut` INT,
  PRIMARY KEY (`ma_dv_cdha`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_cls` (
  `ma_trang_thai` VARCHAR(64) NOT NULL,
  `ten_trang_thai` VARCHAR(512),
  `loai` VARCHAR(512),
  PRIMARY KEY (`ma_trang_thai`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_time` (
  `time_key` INT NOT NULL,
  `gio` INT,
  `phut` INT,
  `khung_gio` VARCHAR(512),
  PRIMARY KEY (`time_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_phong_mo` (
  `ma_phong_mo` VARCHAR(64) NOT NULL,
  `ten_phong_mo` VARCHAR(512),
  PRIMARY KEY (`ma_phong_mo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_dich_vu` (
  `ma_dv_phau_thuat` VARCHAR(64) NOT NULL,
  `ten_dv_phau_thuat` VARCHAR(512),
  `time_tieu_chuan_phau_thuat` INT,
  PRIMARY KEY (`ma_dv_phau_thuat`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_phong_mo` (
  `ma_trang_thai_phong_mo` INT NOT NULL,
  `ten_trang_thai_phong_mo` VARCHAR(512),
  PRIMARY KEY (`ma_trang_thai_phong_mo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_dvt` (
  `dvt_ma` VARCHAR(64) NOT NULL,
  `dvt_ten` VARCHAR(512),
  PRIMARY KEY (`dvt_ma`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_vat_tu` (
  `ma_vat_tu` VARCHAR(64) NOT NULL,
  `ten_vat_tu` VARCHAR(512),
  `nhom_vat_tu` VARCHAR(512),
  `dvt_ma` VARCHAR(512),
  PRIMARY KEY (`ma_vat_tu`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_tai_bien` (
  `ma_tt_tai_bien` INT NOT NULL,
  `mo_ta_tt_tai_bien` VARCHAR(512),
  PRIMARY KEY (`ma_tt_tai_bien`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_tu_vong` (
  `ma_tinh_trang_tv` INT NOT NULL,
  `mo_ta_tinh_trang_tv` VARCHAR(512),
  PRIMARY KEY (`ma_tinh_trang_tv`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_phan_nhom_abc` (
  `ma_nhom_ABC` VARCHAR(64) NOT NULL,
  `mo_ta_nhom_ABC` VARCHAR(512),
  PRIMARY KEY (`ma_nhom_ABC`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_phan_nhom_ven` (
  `ma_nhom_VEN` VARCHAR(64) NOT NULL,
  `mo_ta_nhom_VEN` VARCHAR(512),
  PRIMARY KEY (`ma_nhom_VEN`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_kho` (
  `ma_kho` VARCHAR(64) NOT NULL,
  `ten_kho` VARCHAR(512),
  PRIMARY KEY (`ma_kho`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_thuoc_vtyt` (
  `ma_thuoc_vtyt` VARCHAR(64) NOT NULL,
  `ten_thuoc_vtyt` VARCHAR(512),
  `ten_hoat_chat` VARCHAR(512),
  `ma_duong_dung` VARCHAR(512),
  `duong_dung` VARCHAR(512),
  `ham_luong` VARCHAR(512),
  `so_dang_ky` VARCHAR(512),
  `don_vi_tinh` VARCHAR(512),
  `ma_nhom_byt` VARCHAR(512),
  `phan_loai` VARCHAR(512),
  `co_dau_thau` TINYINT(1),
  `so_qd_thau` VARCHAR(512),
  `so_luong_thau` DOUBLE,
  `don_gia_thau` DOUBLE,
  `sl_ton_min` DOUBLE,
  `ma_nhom_ABC` VARCHAR(512),
  `ma_nhom_VEN` VARCHAR(512),
  PRIMARY KEY (`ma_thuoc_vtyt`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_kham_chua_benh` (
  `so_kham_benh_id` VARCHAR(64) NOT NULL,
  `benh_nhan_ma` VARCHAR(512),
  `benh_nhan_ten` VARCHAR(512),
  `ma_nhan_vien` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `trang_thai_kham_id` INT,
  `trang_thai_xn_id` INT,
  `ma_tt_thanh_toan` INT,
  `trang_thai_ylenh_thuoc` VARCHAR(512),
  `is_ca_cap_cuu` TINYINT(1),
  `is_phan_cong_KCB` TINYINT(1),
  `trang_thai_nhap_vien` TINYINT(1),
  `time_dang_ky_kham` DATETIME,
  `time_bat_dau_kham` DATETIME,
  `time_chi_dinh_cls` DATETIME,
  `time_lay_mau` DATETIME,
  `time_chay_may_xn` DATETIME,
  `time_tra_ket_qua_xn` DATETIME,
  `time_ra_ylenh` DATETIME,
  `time_thanh_toan` DATETIME,
  `time_xuat_thuoc` DATETIME,
  `time_hoan_thanh` DATETIME,
  PRIMARY KEY (`so_kham_benh_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_dieu_tri` (
  `luot_dieu_tri_id` BIGINT NOT NULL,
  `ma_benh_nhan` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `ma_bac_si_dt` VARCHAR(512),
  `ma_giuong_benh` VARCHAR(512),
  `time_nhap_vien_dt` DATETIME,
  `trang_thai` INT,
  `time_ra_vien` DATETIME,
  `so_ngay_dt` DOUBLE,
  `is_nguy_kich` TINYINT(1),
  PRIMARY KEY (`luot_dieu_tri_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_giuong_thay_doi` (
  `thay_doi_giuong_id` BIGINT NOT NULL,
  `luot_dieu_tri_id` BIGINT,
  `ma_benh_nhan` VARCHAR(512),
  `loai_su_kien_giuong_id` INT,
  `ma_phong_ban` VARCHAR(512),
  `ma_giuong_benh` VARCHAR(512),
  `time_bat_dau_nam` DATETIME,
  `time_ket_thuc_nam` DATETIME,
  `so_ngay_dt` DOUBLE,
  `reason` VARCHAR(512),
  PRIMARY KEY (`thay_doi_giuong_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_giuong_hang_ngay_snapshot` (
  `snapshot_key` BIGINT NOT NULL,
  `ngay_key` INT,
  `ma_giuong_benh_key` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `da_su_dung_flag` TINYINT(1),
  `ma_benh_nhan_key` VARCHAR(512),
  `luot_dieu_tri_id` BIGINT,
  `so_gio_su_dung` DOUBLE,
  PRIMARY KEY (`snapshot_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_ket_qua_xn` (
  `id_kq_xn` BIGINT NOT NULL,
  `ma_benh_nhan` VARCHAR(512),
  `ma_xn` VARCHAR(512),
  `ma_bs_dieu_tri` VARCHAR(512),
  `ma_khoa_cd` VARCHAR(512),
  `ma_trang_thai_cls` VARCHAR(512),
  `date_key_chi_dinh` INT,
  `date_key_tra_kq` INT,
  `ma_mau` VARCHAR(512),
  `ma_phieu_cd` VARCHAR(512),
  `gia_tri_so` DOUBLE,
  `gia_tri_text` VARCHAR(512),
  `don_vi` VARCHAR(512),
  `ref_low` DOUBLE,
  `ref_high` DOUBLE,
  `critical_low` DOUBLE,
  `critical_high` DOUBLE,
  `is_critical` TINYINT(1),
  `is_abnormal` TINYINT(1),
  `t_chi_dinh` DATETIME,
  `t_lay_mau` DATETIME,
  `t_thuc_hien` DATETIME,
  `t_tra_kq` DATETIME,
  `tat_phut` INT,
  PRIMARY KEY (`id_kq_xn`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_cdha` (
  `id_cdha` BIGINT NOT NULL,
  `ma_benh_nhan` VARCHAR(512),
  `ma_dv_cdha` VARCHAR(512),
  `ma_modality` VARCHAR(512),
  `ma_bs_doc` VARCHAR(512),
  `ma_khoa_cd` VARCHAR(512),
  `ma_trang_thai` VARCHAR(512),
  `date_key_chi_dinh` INT,
  `date_key_tra_kq` INT,
  `ma_phieu_cd` VARCHAR(512),
  `accession_number` VARCHAR(512),
  `t_chi_dinh` DATETIME,
  `t_thuc_hien` DATETIME,
  `t_tra_kq` DATETIME,
  `tat_phut` INT,
  PRIMARY KEY (`id_cdha`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_pacs_storage` (
  `date_key` INT NOT NULL,
  `time_key` INT NOT NULL,
  `dung_luong_da_dung_gb` DOUBLE,
  `tong_dung_luong_gb` DOUBLE,
  `ty_le_su_dung` DOUBLE,
  PRIMARY KEY (`date_key`, `time_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_phau_thuat` (
  `ca_phau_thuat_id` VARCHAR(64) NOT NULL,
  `benh_nhan_ma` VARCHAR(512),
  `benh_nhan_ten` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `ma_phong_mo` VARCHAR(512),
  `ma_dich_vu` VARCHAR(512),
  `ten_dich_vu` VARCHAR(512),
  `phuong_phap_pttt` VARCHAR(512),
  `phuong_phap_vo_cam` VARCHAR(512),
  `time_bat_dau_phau_thuat` DATETIME,
  `time_ket_thuc_phau_thuat` DATETIME,
  `time_tieu_chuan_phau_thuat` INT,
  `ma_trang_thai_phong_mo` INT,
  `bac_si_pt` VARCHAR(512),
  `phu_mo_1` VARCHAR(512),
  `phu_mo_2` VARCHAR(512),
  `bac_si_gay_me` VARCHAR(512),
  `phu_me_1` VARCHAR(512),
  `phu_me_2` VARCHAR(512),
  `dieu_duong` VARCHAR(512),
  `ma_tt_tai_bien` INT,
  `ma_tinh_trang_tv` INT,
  `ngay_key` INT,
  `ma_vtth_phong_mo` VARCHAR(64) NOT NULL,
  `dvt` VARCHAR(512),
  `so_luong_vtth` DOUBLE,
  PRIMARY KEY (`ca_phau_thuat_id`, `ma_vtth_phong_mo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_vat_tu_phau_thuat` (
  `vat_tu_ca_mo_id` VARCHAR(64) NOT NULL,
  `ca_phau_thuat_id` VARCHAR(512),
  `ma_vat_tu` VARCHAR(512),
  `ten_vat_tu` VARCHAR(512),
  `so_luong` INT,
  `dvt_ma` VARCHAR(512),
  PRIMARY KEY (`vat_tu_ca_mo_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_ton_kho_snapshot` (
  `ngay_key` INT NOT NULL,
  `ma_thuoc_vtyt` VARCHAR(64) NOT NULL,
  `ma_kho` VARCHAR(64) NOT NULL,
  `so_lo` VARCHAR(64) NOT NULL,
  `han_su_dung` DATE,
  `sl_ton_kho` DOUBLE,
  PRIMARY KEY (`ngay_key`, `ma_kho`, `ma_thuoc_vtyt`, `so_lo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_loai_su_co` (
  `id_loai_su_co` INT,
  `ma_loai_su_co` VARCHAR(64) NOT NULL,
  `loai_su_co_decs` VARCHAR(512),
  PRIMARY KEY (`ma_loai_su_co`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_rca` (
  `ma_trang_thai` VARCHAR(64) NOT NULL,
  `mo_ta_trang_thai_RCA` VARCHAR(512),
  `la_da_dong` TINYINT(1),
  PRIMARY KEY (`ma_trang_thai`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_phan_tieu_chi_cl` (
  `id_phan_tieu_chi` INT,
  `ma_phan` VARCHAR(64) NOT NULL,
  `ten_phan` VARCHAR(512),
  `so_tieu_chi` INT,
  PRIMARY KEY (`ma_phan`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_tieu_chi_chat_luong` (
  `id_tieu_chi` INT,
  `ma_tieu_chi` VARCHAR(64) NOT NULL,
  `ten_tieu_chi` VARCHAR(512),
  `ma_phan` VARCHAR(512),
  `ma_chuong` VARCHAR(512),
  `ten_chuong` VARCHAR(512),
  `diem_toi_da` INT,
  `phien_ban_bo_tieu_chi` VARCHAR(512),
  `la_tieu_chi_dac_thu` TINYINT(1),
  PRIMARY KEY (`ma_tieu_chi`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_ky_danh_gia` (
  `id_ky_danh_gia` INT,
  `ma_ky` VARCHAR(64) NOT NULL,
  `ten_ky` VARCHAR(512),
  `loai_ky` VARCHAR(512),
  `nam` INT,
  `so_ky` INT,
  `ngay_bat_dau` DATE,
  `ngay_ket_thuc` DATE,
  PRIMARY KEY (`ma_ky`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_chi_tieu_ksnk` (
  `id_chi_tieu_ksnk` INT,
  `ma_chi_tieu_ksnk` VARCHAR(64) NOT NULL,
  `ten_chi_tieu_ksnk` VARCHAR(512),
  `nhom_chi_tieu` VARCHAR(512),
  `ten_tu_so` VARCHAR(512),
  `ten_mau_so` VARCHAR(512),
  `he_so_quy_doi` INT,
  `don_vi_tinh` VARCHAR(512),
  `nguong_khuyen_cao_who` DOUBLE,
  `nguong_noi_bo` DOUBLE,
  `chieu_tot` VARCHAR(512),
  PRIMARY KEY (`ma_chi_tieu_ksnk`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_su_co_y_khoa` (
  `id_su_co` VARCHAR(64) NOT NULL,
  `phan_loai_su_co` VARCHAR(512),
  `ma_loai_su_co` VARCHAR(512),
  `ma_trang_thai_RCA` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `mo_ta_su_co` VARCHAR(512),
  `time_ghi_nhan_su_co` DATETIME,
  `time_deadline_xu_ly` DATETIME,
  PRIMARY KEY (`id_su_co`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_danh_gia_tieu_chi_chat_luong` (
  `ma_ky` VARCHAR(64) NOT NULL,
  `ma_tieu_chi` VARCHAR(64) NOT NULL,
  `ma_phan` VARCHAR(512),
  `ma_phong_ban` VARCHAR(64) NOT NULL,
  `diem_danh_gia` DOUBLE,
  `co_du_lieu` TINYINT(1),
  `ban_ghi_hieu_luc` TINYINT(1),
  `nguon_du_lieu` VARCHAR(512),
  `ghi_chu` VARCHAR(512),
  PRIMARY KEY (`ma_ky`, `ma_tieu_chi`, `ma_phong_ban`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_giam_sat_nhiem_khuan` (
  `ma_ky` VARCHAR(64) NOT NULL,
  `ma_chi_tieu_ksnk` VARCHAR(64) NOT NULL,
  `ma_phong_ban` VARCHAR(64) NOT NULL,
  `so_ca_nhiem_khuan` INT,
  `so_ngay_nguy_co` INT,
  `ty_le` DOUBLE,
  `nguong_ap_dung` DOUBLE,
  `dat_nguong` TINYINT(1),
  `diem_danh_gia` DOUBLE,
  `ghi_chu` VARCHAR(512),
  PRIMARY KEY (`ma_ky`, `ma_chi_tieu_ksnk`, `ma_phong_ban`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_doi_tuong_thanh_toan` (
  `doi_tuong_key` INT NOT NULL,
  `ten_doi_tuong` VARCHAR(512),
  `nhom` VARCHAR(512),
  PRIMARY KEY (`doi_tuong_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_dich_vu_vien_phi` (
  `ma_dich_vu` VARCHAR(64) NOT NULL,
  `ten_dich_vu` VARCHAR(512),
  `loai_dich_vu` VARCHAR(512),
  `don_gia_chuan` DOUBLE,
  PRIMARY KEY (`ma_dich_vu`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_ma_benh_icd10` (
  `ma_benh_ICD10` VARCHAR(64) NOT NULL,
  `ma_benh_ICD10_ten` VARCHAR(512),
  PRIMARY KEY (`ma_benh_ICD10`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_hs_bhyt` (
  `ma_trang_thai_BHYT` VARCHAR(64) NOT NULL,
  `mo_ta_trang_thai` VARCHAR(512),
  `la_ket_qua_cuoi` TINYINT(1),
  PRIMARY KEY (`ma_trang_thai_BHYT`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_dot_dieu_tri` (
  `luot_dieu_tri_id` BIGINT NOT NULL,
  `benh_nhan_key` VARCHAR(512),
  `ngay_vao` DATE,
  `doi_tuong_key` INT,
  `doi_tuong_hien_hanh` VARCHAR(512),
  `hieu_luc_tu` DATETIME NOT NULL,
  `hieu_luc_den` DATETIME,
  `is_current` TINYINT(1),
  PRIMARY KEY (`luot_dieu_tri_id`, `hieu_luc_tu`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_chi_dinh_dich_vu` (
  `id_chi_dinh` VARCHAR(64) NOT NULL,
  `date_key` INT,
  `time_key` INT,
  `ma_benh_nhan` VARCHAR(512),
  `ma_dich_vu` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `ma_nhan_vien` VARCHAR(512),
  `doi_tuong_key` INT,
  `luot_dieu_tri_id` BIGINT,
  `so_luong` DOUBLE,
  `don_gia` DOUBLE,
  `thanh_tien` DOUBLE,
  `trang_thai` VARCHAR(512),
  PRIMARY KEY (`id_chi_dinh`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_thu_ngan` (
  `id_thu_ngan` VARCHAR(64) NOT NULL,
  `date_key` INT,
  `time_key` INT,
  `ma_benh_nhan` VARCHAR(512),
  `ma_dich_vu` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `ma_nhan_vien` VARCHAR(512),
  `doi_tuong_key` INT,
  `luot_dieu_tri_id` BIGINT,
  `time_vao_vien` DATETIME,
  `time_ra_vien` DATETIME,
  `so_phieu` VARCHAR(512),
  `loai_phieu` VARCHAR(512),
  `thanh_tien` DOUBLE,
  `bhyt_tra` DOUBLE,
  `bh_tu_tra` DOUBLE,
  `bn_tra` DOUBLE,
  `bncct` DOUBLE,
  `bntt` DOUBLE,
  `la_doanh_thu` TINYINT(1),
  PRIMARY KEY (`id_thu_ngan`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_ra_soat_ho_so_bhyt` (
  `ma_ho_so` VARCHAR(64) NOT NULL,
  `ma_benh_nhan` VARCHAR(512),
  `ma_phong_ban` VARCHAR(512),
  `ma_benh_chinh` VARCHAR(512),
  `doi_tuong_key` INT,
  `ma_nhan_vien` VARCHAR(512),
  `luot_dieu_tri_id` BIGINT,
  `time_vao_vien` DATETIME,
  `time_ra_vien` DATETIME,
  `tong_chi` DOUBLE,
  `bhxh_de_nghi_tt` DOUBLE,
  `bn_tu_tra` DOUBLE,
  `kq_ra_soat` VARCHAR(512),
  `so_tien_rui_ro` DOUBLE,
  `loi_RPA` VARCHAR(512),
  `de_xuat` VARCHAR(512),
  `time_doi_soat` DATETIME,
  `time_gui_ho_so` DATETIME,
  `lan_nop_dau` TINYINT(1),
  `trang_thai_hien_tai` VARCHAR(512),
  `time_BHXH_tra_ket_qua` DATETIME,
  PRIMARY KEY (`ma_ho_so`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_ke_hoach_doanh_thu` (
  `thang_key` INT NOT NULL,
  `ma_phong_ban` VARCHAR(64) NOT NULL,
  `ke_hoach_doanh_thu` DOUBLE,
  PRIMARY KEY (`thang_key`, `ma_phong_ban`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_loai_chung_chi` (
  `ma_loai` VARCHAR(64) NOT NULL,
  `ten_loai` VARCHAR(512),
  PRIMARY KEY (`ma_loai`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_trang_thai_lam_viec` (
  `ma_trang_thai` VARCHAR(64) NOT NULL,
  `ten_trang_thai` VARCHAR(512),
  `la_vang_mat` TINYINT(1),
  PRIMARY KEY (`ma_trang_thai`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_ca_truc` (
  `ma_ca_truc` VARCHAR(64) NOT NULL,
  `ten_ca` VARCHAR(512),
  `gio_bat_dau` VARCHAR(512),
  `gio_ket_thuc` VARCHAR(512),
  PRIMARY KEY (`ma_ca_truc`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `dim_chung_chi_hanh_nghe` (
  `id_chung_chi` VARCHAR(64) NOT NULL,
  `ma_nhan_vien` VARCHAR(512),
  `ma_loai_chung_chi` VARCHAR(512),
  `ma_so_chung_chi` VARCHAR(512),
  `ngay_cap` DATE,
  `ngay_het_han` DATE,
  `co_con_hieu_luc` TINYINT(1),
  PRIMARY KEY (`id_chung_chi`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_kpi_van_hanh` (
  `thang_key` INT NOT NULL,
  `ma_nhan_vien` VARCHAR(64) NOT NULL,
  `ma_phong_ban` VARCHAR(512),
  `kpi_phan_tram` DOUBLE,
  `kpi_muc_tieu` DOUBLE,
  `ma_trang_thai_hoat_dong` VARCHAR(512),
  PRIMARY KEY (`thang_key`, `ma_nhan_vien`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_cme_tich_luy` (
  `thang_key` INT NOT NULL,
  `ma_nhan_vien` VARCHAR(64) NOT NULL,
  `id_chung_chi_hanh_nghe` VARCHAR(512),
  `dinh_muc_gio` INT,
  `so_gio_tich_luy` INT,
  `so_hieu_cc_dt` VARCHAR(512),
  `ngay_cap_cc_dt` DATE,
  PRIMARY KEY (`thang_key`, `ma_nhan_vien`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `fact_ca_truc_khoa_ngay` (
  `ngay_key` INT NOT NULL,
  `ma_phong_ban` VARCHAR(64) NOT NULL,
  `ma_ca_truc` VARCHAR(64) NOT NULL,
  `so_dinh_bien` INT,
  `so_da_phan_cong` INT,
  `so_thieu` INT,
  PRIMARY KEY (`ngay_key`, `ma_phong_ban`, `ma_ca_truc`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
