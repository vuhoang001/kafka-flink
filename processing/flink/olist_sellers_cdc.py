from cdc_common import run_cdc


CDC_TABLES = [
    {
        "name":     "sellers",
        "topic":    "cdc.olist.sellers",
        "columns":  "seller_id STRING, zip_code_prefix STRING, city STRING, state STRING, updated_at STRING",
        "pk":       "seller_id",
        "group_id": "flink-olist-sellers",
    }
]


if __name__ == "__main__":
    run_cdc(CDC_TABLES, pipeline_name="olist-cdc-bronze")