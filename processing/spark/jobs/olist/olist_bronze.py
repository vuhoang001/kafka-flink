from pyspark.sql import functions as F
from spark_session import get_spark
from olist_comon import DATA_FILE, FILES, CSV_OPTIONS, read_csv


def load_bronze(spark, file_name, short): 
    df = read_csv(spark, file_name)

    df = df.withColumn("_ingested_at", F.current_timestamp())
    df = df.withColumn("_source_file", F.lit(file_name))

    table = f"iceberg.bronze.olist_{short}"
    
    df.writeTo(table).using("iceberg").createOrReplace()



def main():
    spark = get_spark("olist_bronze")
    spark.sql("CREATE NAMESPACE IF NOT EXISTS iceberg.bronze")   # tạo schema bronze nếu chưa có

    for file_name, short in FILES.items():
        load_bronze(spark, file_name, short)

    spark.stop()
    print("Bronze load xong.")


if __name__ == "__main__":
    main()
    
    
    
