-- Singular test: nhanviencode phải dài hơn 3 ký tự.
-- dbt coi test là FAIL nếu query trả về >= 1 dòng — nên SELECT ra các dòng VI PHẠM.
-- severity='warn' để không chặn pipeline (10 mã ngắn là tài khoản test/dummy đã biết);
-- đổi thành 'error' khi nào muốn chặn cứng.
{{ config(severity='error') }}

select
    nhanviencode,
    length(nhanviencode) as len
from {{ source('hdos_silver', 'nhanvien') }}
where nhanviencode is null
   or length(nhanviencode) <= 3
