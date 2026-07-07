-- PK của order_items là CẶP (order_id, order_item_id) — order_id một mình KHÔNG unique.
-- Fail nếu cặp khoá xuất hiện > 1 lần (Silver đã dedup nên kỳ vọng 0 dòng).
select
    order_id,
    order_item_id,
    count(*) as n
from {{ source('olist_silver', 'olist_order_items') }}
group by order_id, order_item_id
having count(*) > 1
