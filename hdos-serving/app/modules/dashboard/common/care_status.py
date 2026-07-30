"""Danh mục 7 TRẠNG THÁI của luồng khám ngoại trú (spec 15–21).

Đây là một danh mục CỐ ĐỊNH do spec định nghĩa, KHÔNG phải một dim trong silver:
`dim_trang_thai_kham` chỉ có 3 giá trị (Đang chờ / Đang khám / Đã khám xong), còn
7 ô trên widget là tổ hợp của trạng thái khám × trạng thái xét nghiệm × cột mốc
thời gian. Vì vậy nó sống trong code, cạnh nhau với điều kiện SQL của nó.

`ma` là khoá bền (front-end khớp icon/màu theo nó), `ten` là nhãn hiển thị, `mo_ta`
là đúng cột "Ý nghĩa" của spec — front-end đưa vào tooltip để người xem hiểu ô đó
đếm cái gì mà không phải tra tài liệu.

Thứ tự trong tuple LÀ thứ tự trên trục biểu đồ: theo LUỒNG đi của bệnh nhân, không
theo số lượng. Sắp theo số lượng thì mỗi lần refresh các cột lại nhảy chỗ và không
ai đọc được phễu.

⚠️ Thêm/bớt trạng thái thì phải sửa CẢ `DIEU_KIEN` trong
`features/care_status/repository.py` — hai chỗ khớp nhau theo `ma`.
"""

TRANG_THAI = (
    ("dang_ky", "Đăng ký khám",
     "Tổng số lượt đăng ký khám trong ngày"),
    ("cho_kham", "Chờ khám",
     "Bệnh nhân đang ngồi đợi gọi vào phòng khám"),
    ("dang_kham", "Đang khám",
     "Bác sĩ đang khám lâm sàng lần 1 (chưa chỉ định đi xét nghiệm)"),
    ("cho_cls", "Chờ CLS",
     "Bệnh nhân đã rời phòng khám, đang đi lấy mẫu hoặc đang đợi máy chạy"),
    ("nhan_kq", "Nhận KQ",
     "Đã có kết quả trên máy, bệnh nhân đang quay lại phòng khám đợi bác sĩ đọc kết luận"),
    ("ke_don", "Kê đơn",
     "Bác sĩ cho về, đã kê đơn"),
    ("hoan_thanh", "Hoàn thành",
     "Lượt khám đã đóng hoàn toàn, bệnh nhân đã rời khỏi khu khám ngoại trú"),
)
