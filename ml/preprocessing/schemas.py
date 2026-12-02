"""Arrow contracts. Later stages extend the raw event and retain its lineage."""

import pyarrow as pa

from ml.data_collection.verify_dataset import EVENT_COLUMNS


def field(name, dtype, nullable=False):
    return pa.field(name, dtype, nullable=nullable)


TEXT = pa.string()
RAW = pa.schema([field(name, TEXT) for name in EVENT_COLUMNS])
SOURCE = [
    field("source_sha256", TEXT),
    field("source_line", pa.int64()),
    field("policy_version", TEXT),
    field("quality_flags", pa.list_(TEXT)),
]
TRACED = list(RAW) + SOURCE
CLEANED = pa.schema([*TRACED, field("timestamp_utc", pa.timestamp("s", tz="UTC"))])
QUARANTINED = pa.schema([*TRACED, field("reason", TEXT), field("survivor_line", pa.int64(), True)])
IDENTITY = pa.schema(
    [
        *CLEANED,
        field("identity_namespace", TEXT),
        field("recording_key", TEXT, True),
        field("artist_key", TEXT, True),
        field("title_key", TEXT, True),
    ]
)
PROCESSED = pa.schema(
    [
        *IDENTITY,
        field("partition", TEXT),
        field("user_index", pa.int32(), True),
        field("item_index", pa.int32(), True),
    ]
)
SCHEMAS = dict(
    raw=RAW,
    cleaned=CLEANED,
    quarantined=QUARANTINED,
    identity_resolved=IDENTITY,
    processed=PROCESSED,
)


def validate_table(stage: str, table: pa.Table) -> None:
    """Check names, order, types, nullability and actual required values."""
    if stage not in SCHEMAS or table.schema != SCHEMAS[stage]:
        raise ValueError(f"Unexpected schema for {stage}")
    table.validate(full=True)
    for column in table.schema:
        if not column.nullable and table[column.name].null_count:
            raise ValueError(f"Missing required values in {column.name}")
