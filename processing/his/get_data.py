import psycopg2

conn = psycopg2.connect(
    host="14.224.138.121",
    port=16386,
    dbname="cloud_testsnbn_0604",
    user="foxai_01",
    password="123",
    connect_timeout=10,
)

cur = conn.cursor()
cur.execute("""
    SELECT serviceinvoiceid, patientrecordid, invoicedate, *
    FROM public.tb_serviceinvoice
    ORDER BY serviceinvoiceid DESC
    LIMIT 20
""")
rows = cur.fetchall()

for row in rows:
    print(row)

cur.close()
conn.close()
