import os
import csv
from pathlib import Path
import snowflake.connector
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend
from credentials import (
    SNOWFLAKE_ACCOUNT,
    SNOWFLAKE_USER,
    SNOWFLAKE_ROLE,
    SNOWFLAKE_WAREHOUSE,
    SNOWFLAKE_DATABASE,
    SNOWFLAKE_SCHEMA,
    SNOWFLAKE_PRIVATE_KEY_PATH,
    OUTPUT_CSV_PATH
)

# =========================
# Snowflake Connection
# =========================

# =========================
# Snowflake Connection
# =========================

def connect_snowflake():
    """Connect to Snowflake using an unencrypted private key file."""

    private_key_path = Path(SNOWFLAKE_PRIVATE_KEY_PATH).resolve()

    with open(private_key_path, "rb") as key_file:
        private_key = serialization.load_pem_private_key(
            key_file.read(),
            password=None,  # key was generated with -nocrypt
            backend=default_backend()
        )

    private_key_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )

    conn = snowflake.connector.connect(
        account=SNOWFLAKE_ACCOUNT,
        user=SNOWFLAKE_USER,
        private_key=private_key_bytes,
        role=SNOWFLAKE_ROLE,
        warehouse=SNOWFLAKE_WAREHOUSE,
        database=SNOWFLAKE_DATABASE,
        schema=SNOWFLAKE_SCHEMA,
    )

    return conn

QUERY = f"""
SELECT 
    $6 AS "SKU ID",
    
    TO_VARCHAR(TO_DATE($27, 'MM/DD/YYYY HH12:MI:SS AM'), 'MM/DD/YYYY') AS "Date",
    
    SUM(CASE WHEN TRY_TO_DECIMAL($25) = 0 THEN TRY_TO_DECIMAL($10) ELSE 0 END) AS "No_of_Sample",
    
    ROUND(
        SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($13) ELSE 0 END) - 
        SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($15) ELSE 0 END)
    , 2) AS "Revenue",
    
    SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($10) ELSE 0 END) AS "Units Sold",
    
    COALESCE(
    ROUND(
        (SUM(TRY_TO_DECIMAL($14)) / 
        NULLIF(SUM(TRY_TO_DECIMAL($13)) - SUM(TRY_TO_DECIMAL($15)), 0)) * 100
    , 2), 0.00) AS "TT Discount %",
    
    COALESCE(
    ROUND(
        (SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($16) ELSE 0 END) + 
         SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($14) ELSE 0 END)) / 
        NULLIF(SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($10) ELSE 0 END), 0)
    , 2), 0.00) AS "ASP for Seller",
    
    COALESCE(
    ROUND(
        (SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($25) ELSE 0 END) - 
         SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($24) ELSE 0 END)) / 
        NULLIF(SUM(CASE WHEN TRY_TO_DECIMAL($25) <> 0 THEN TRY_TO_DECIMAL($10) ELSE 0 END), 0)
    , 2), 0.00) AS "ASP for Customer"

FROM @snowflake_learning_db.TikTok_Sample.excel_stage/Tiktok_Sample_Order_Reportcsv.csv
(FILE_FORMAT => 'tiktok_csv_format')
WHERE 
    $2 NOT LIKE '%Canceled%' 
-- Use the raw TO_DATE in GROUP BY to ensure logical grouping
GROUP BY $6, TO_DATE($27, 'MM/DD/YYYY HH12:MI:SS AM')
ORDER BY TO_DATE($27, 'MM/DD/YYYY HH12:MI:SS AM') ASC, "Revenue" DESC;
"""


# =========================
# Example Usage
# =========================


if __name__ == "__main__":
    conn = connect_snowflake()
    cur = conn.cursor()

    try:
        cur.execute(QUERY)
        rows = cur.fetchall()
        columns = [desc[0] for desc in cur.description]

        #only to download the file in local system, not to upload it to snowflake stage
        with open(OUTPUT_CSV_PATH, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(columns)  # Write header
            writer.writerows(rows)    # Write data rows
    finally:
        cur.close()
        conn.close()