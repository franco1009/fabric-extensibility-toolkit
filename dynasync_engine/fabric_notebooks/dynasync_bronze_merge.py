# DynaSync Bronze Merge Notebook
# Run this notebook inside Fabric, attached to the Bronze Lakehouse.
# It reads JSONL landing files written by DynaSync and creates/updates Delta tables.

from pyspark.sql import functions as F
from delta.tables import DeltaTable

# Parameters to set in Fabric pipeline/notebook UI
TABLE_NAME = "account"
LANDING_KIND = "full"  # full or incremental
PRIMARY_KEY = None      # optional. If None, notebook tries <table>id, e.g. accountid

landing_path = f"Files/dynasync/landing/{TABLE_NAME}/{LANDING_KIND}/*.jsonl"
df = spark.read.json(landing_path)

if PRIMARY_KEY is None:
    PRIMARY_KEY = f"{TABLE_NAME}id"

# Normalize deletes from Dataverse delta responses if present.
# Dataverse deleted rows usually include @removed. Keep it as a marker column.
clean_cols = [c.replace("@", "_").replace(".", "_") for c in df.columns]
df = df.toDF(*clean_cols)

# Add ingestion metadata
batch_df = df.withColumn("_dynasync_ingested_at", F.current_timestamp())

# Create table if missing. For the first version, append full batches and incremental batches.
# For true upsert, make sure PRIMARY_KEY exists and use Delta MERGE below.
target = f"Tables/{TABLE_NAME}"

try:
    delta = DeltaTable.forPath(spark, target)
    if PRIMARY_KEY in batch_df.columns:
        (delta.alias("t")
         .merge(batch_df.alias("s"), f"t.{PRIMARY_KEY} = s.{PRIMARY_KEY}")
         .whenMatchedUpdateAll()
         .whenNotMatchedInsertAll()
         .execute())
    else:
        batch_df.write.format("delta").mode("append").save(target)
except Exception:
    batch_df.write.format("delta").mode("overwrite").save(target)
