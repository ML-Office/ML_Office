from datetime import timedelta
from feast import Entity, FeatureView, Field, FileSource
from feast.types import String, Float32

# Entity
user = Entity(name="user_id", join_keys=["id"])

# Source (MySQL 테이블을 참조할 수도 있음)
user_source = FileSource(
    path="data/user_table.parquet",  # 또는 MySQL connector로 변경 가능
    timestamp_field="event_timestamp",
)

# Feature View
user_features = FeatureView(
    name="user_features",
    entities=[user],
    ttl=timedelta(days=30),
    schema=[
        Field(name="name", dtype=String),
        Field(name="features", dtype=Float32),
    ],
    source=user_source,
)

