import os
from decimal import Decimal
from datetime import datetime, timezone
import boto3


def _to_ddb_number(x):
    # DynamoDB recomienda Decimal para floats
    if x is None:
        return None
    return Decimal(str(float(x)))


def get_table():
    region = os.getenv("AWS_REGION", "us-east-1")
    table_name = os.getenv("DDB_TABLE", "climate_metrics")
    ddb = boto3.resource("dynamodb", region_name=region)
    return ddb.Table(table_name)


def put_daily_item(location_id: str, date_str: str, tmin, tmax, tmean, source: str):
    table = get_table()
    now = datetime.now(timezone.utc).isoformat()

    item = {
        "LOCATION": location_id,
        "SK": f"DAY#{date_str}",                 # sort key
        "date": date_str,
        "tmin": _to_ddb_number(tmin),
        "tmax": _to_ddb_number(tmax),
        "tmean": _to_ddb_number(tmean),
        "source": source,
        "updated_at": now,
        "type": "daily",
    }
    table.put_item(Item=item)


def put_month_item(location_id: str, ym: str, tmean_month, source: str):
    table = get_table()
    now = datetime.now(timezone.utc).isoformat()

    item = {
        "LOCATION": location_id,
        "SK": f"MONTH#{ym}",
        "month": ym,
        "tmean_month": _to_ddb_number(tmean_month),
        "source": source,
        "updated_at": now,
        "type": "monthly",
    }
    table.put_item(Item=item)


def put_hourly_item(location_id: str, timestamp: str, temperature, source: str):
    table = get_table()
    now = datetime.now(timezone.utc).isoformat()

    item = {
        "LOCATION": location_id,
        "SK": f"HOUR#{timestamp}",
        "timestamp": timestamp,
        "temperature": _to_ddb_number(temperature),
        "source": source,
        "updated_at": now,
        "type": "hourly",
    }
    table.put_item(Item=item)


def query_items(location_id: str, sk_begins_with: str):
    """
    Query by LOCATION + begins_with(SK, ...)
    Requires DynamoDB table primary keys:
      - Partition key: LOCATION (String)
      - Sort key: SK (String)
    """
    table = get_table()
    resp = table.query(
        KeyConditionExpression=boto3.dynamodb.conditions.Key("LOCATION").eq(location_id)
        & boto3.dynamodb.conditions.Key("SK").begins_with(sk_begins_with)
    )
    return resp.get("Items", [])
