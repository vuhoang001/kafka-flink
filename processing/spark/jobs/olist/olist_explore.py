from pyspark.sql import functions as F
from spark_session import get_spark

from olist.olist_comon import DATA_FILE, FILES, CSV_OPTIONS, read_csv


VALUE_COLS = {
    "orders":         ["order_status"],
    "order_payments": ["payment_type"],
    "order_reviews":  ["review_score"], 
}
    
def null_report(df): 
    total = df.count() 
    exprs = [
        F.count(F.when(F.col(c).isNull(), 1)).alias(c)
        for c in df.columns
    ]

    row = df.agg(*exprs).collect()[0]
    
    print(f"\nNull report (total={total}):")

    for c in df.columns: 
        n = row[c]
        pct = 100.0 * n / total if total else 0.0
        flag = "!" if pct > 0 else ""
        print(f"{c}: {n} ({pct:.2f}%) {flag}")


def explore(spark, file_name, short): 
    print(f"\n\n{'#' * 70}\nEXPLORING {file_name} (short={short})\n{'#' * 70}")
    df = read_csv(spark, file_name)

    df.printSchema() 

    total = df.count()
    df.show(5, truncate=False)
    null_report(df)

def main(): 
    spark = get_spark("olist_explore")
    for file_name, short in FILES.items():
        explore(spark, file_name, short)
    spark.stop()

    
if __name__ == "__main__":
    main()


    
    

    