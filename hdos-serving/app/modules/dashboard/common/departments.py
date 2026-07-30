"""Tên khoa → mã nhóm khoa (`type`) mà front-end dùng để tô màu và lọc.

Vì sao suy từ TÊN chứ không lấy `dim_phong_ban.loai_phong_ban`: cột đó phân loại
theo LUỒNG ĐIỀU TRỊ ('Cấp cứu' / 'Nội trú' / 'Ngoại trú'), còn front-end lọc theo
CHUYÊN KHOA (critical / ob / peds / surg / med — xem `TYPE_LABELS` trong
`shared/ui/department-filter.ts`). Hai cách phân loại khác nhau; đẩy loai_phong_ban
sang thì dropdown "Nhóm khoa" chỉ còn 2–3 lựa chọn trùng nhau, mất hết ý nghĩa lọc.

⚠️ SONG TRÙNG CÓ CHỦ Ý với `_dept_type` trong `app/shared/gold.py`: hàm đó ánh xạ
tên khoa của WAREHOUSE PARTNER (`dim_department.departmentname`), hàm này ánh xạ
tên khoa của SILVER (`dim_phong_ban.ten_phong_ban`) — hai bộ danh mục khác nhau
nhưng phải ra CÙNG bộ mã, vì front-end chỉ có một bảng màu. Thêm nhóm mới thì sửa
cả hai, nếu không cùng một khoa sẽ đổi màu tuỳ theo widget đang đọc nguồn nào.
"""

# Thứ tự xét CÓ Ý NGHĨA: khoa "Hồi sức ngoại" phải ra 'critical' chứ không phải
# 'surg', nên nhóm nguy kịch xét trước.
#
# Có đủ 8 nhóm chứ không gộp về 'med' cho gọn: `TYPE_LABELS` phía front-end đã có
# nhãn tiếng Việt sẵn cho cả 10 mã, và danh mục khoa hiện tại (Cấp cứu · Sản khoa ·
# Nhi khoa · Ung bướu · Tim mạch · Nội tổng hợp) rơi vào 5 nhóm khác nhau. Gộp
# Ung bướu + Tim mạch + Nội tổng hợp thành 'med' thì dropdown "Nhóm khoa" chỉ còn
# 3 lựa chọn cho 6 khoa — lọc gần như vô dụng.
_RULES = (
    (("hồi sức", "cấp cứu", "gây mê", "icu"), "critical"),
    (("sản", "phụ", "sinh sản"), "ob"),
    (("nhi", "sơ sinh"), "peds"),
    (("ung bướu", "ung thư", "hoá trị", "xạ trị"), "onco"),
    (("tim mạch", "tim", "mạch máu"), "cardio"),
    (("thần kinh", "sọ não", "đột quỵ"), "neuro"),
    (("chỉnh hình", "cột sống"), "ortho"),
    (("ngoại", "phẫu thuật", "chấn thương"), "surg"),
)


def dept_type(name: str | None) -> str:
    """Mã nhóm khoa. Không khớp luật nào → 'med' (nội khoa) như bảng màu cũ."""
    n = (name or "").lower()
    for keys, code in _RULES:
        if any(k in n for k in keys):
            return code
    return "med"
