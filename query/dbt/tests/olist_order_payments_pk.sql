-- PK của order_payments là CẶP (order_id, payment_sequential).
select
    order_id,
    payment_sequential,
    count(*) as n
from {{ source('olist_silver', 'olist_order_payments') }}
group by order_id, payment_sequential
having count(*) > 1
