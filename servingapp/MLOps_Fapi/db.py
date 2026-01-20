import aiomysql
import json
from fastapi import HTTPException
from typing import Optional
from datetime import datetime, timedelta

_db_pool: Optional[aiomysql.Pool] = None

# 기본 MySQL 설정을 여기 둡니다. 필요하면 app.register_db 호출 시 다른 설정을 전달할 수 있습니다.
DEFAULT_MYSQL_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "mlflow123!",
    "db": "user_db",
}

async def _ensure_app_db_table():
    """app_db 테이블이 없으면 생성합니다.

    스키마:
      id INT AUTO_INCREMENT PRIMARY KEY
      features JSON
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    """
    global _db_pool
    if _db_pool is None:
        return
    create_sql = (
        "CREATE TABLE IF NOT EXISTS app_db ("
        "id INT AUTO_INCREMENT PRIMARY KEY,"
        "features JSON NOT NULL,"
        "created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
        ") ENGINE=InnoDB"
    )
    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(create_sql)
            await conn.commit()
    # ensure model_metrics table exists for KSI tracking
    create_metrics_sql = (
        "CREATE TABLE IF NOT EXISTS model_metrics ("
        "id INT AUTO_INCREMENT PRIMARY KEY,"
        "metric_name VARCHAR(100) UNIQUE NOT NULL,"
        "metric_value_double DOUBLE DEFAULT 0,"
        "metric_value_int BIGINT DEFAULT 0,"
        "updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
        ") ENGINE=InnoDB"
    )
    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(create_metrics_sql)
            # ensure a row for KSI counters exists
            try:
                await cur.execute(
                    "INSERT INTO model_metrics (metric_name, metric_value_int, metric_value_double) VALUES (%s, %s, %s)",
                    ("ksi_counters", 0, 0.0),
                )
                await conn.commit()
            except Exception:
                # row may already exist -> ignore
                pass
            
            
    # ensure summary columns exist (features_mean, features_count)
    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            try:
                # MySQL 8 supports ADD COLUMN IF NOT EXISTS
                await cur.execute(
                    "ALTER TABLE app_db ADD COLUMN IF NOT EXISTS features_mean DOUBLE NULL"
                )
            except Exception:
                # fallback: try without IF NOT EXISTS and ignore errors
                try:
                    await cur.execute(
                        "ALTER TABLE app_db ADD COLUMN features_mean DOUBLE NULL"
                    )
                except Exception:
                    pass
            try:
                await cur.execute(
                    "ALTER TABLE app_db ADD COLUMN IF NOT EXISTS features_count INT NULL"
                )
            except Exception:
                try:
                    await cur.execute(
                        "ALTER TABLE app_db ADD COLUMN features_count INT NULL"
                    )
                except Exception:
                    pass
            await conn.commit()

async def init_db(mysql_config: dict = None):
    """비동기 MySQL 풀을 생성하여 모듈 레벨 변수에 저장합니다.

    init 시 `app_db` 테이블 존재 여부도 보장합니다.
    """
    global _db_pool
    cfg = mysql_config or DEFAULT_MYSQL_CONFIG
    _db_pool = await aiomysql.create_pool(**cfg)
    # 테이블 생성 보장
    await _ensure_app_db_table()
    print("✅ MySQL connection pool created and app_db ensured")

async def close_db():
    """데이터베이스 풀을 닫습니다."""
    global _db_pool
    if _db_pool is None:
        return
    _db_pool.close()
    await _db_pool.wait_closed()
    print("🧹 MySQL connection pool closed")

def register_db(app, mysql_config: dict = None):
    """FastAPI 앱에 startup/shutdown 이벤트 핸들러를 등록합니다."""
    # Register an async startup handler that awaits init_db so the pool is
    # definitely initialized before requests arrive.
    async def _startup():
        await init_db(mysql_config)

    app.add_event_handler("startup", _startup)
    # Shutdown handler can be the coroutine function directly
    app.add_event_handler("shutdown", close_db)

async def get_user_from_db(user_id: int):
    """사용자 레코드를 조회합니다. 존재하지 않으면 HTTPException(404)을 발생시킵니다."""
    global _db_pool
    if _db_pool is None:
        raise HTTPException(status_code=500, detail="DB pool not initialized")

    async with _db_pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
            row = await cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="User not found")
            return row

async def insert_input(features: list):
    """/predict 호출 시 들어오는 입력(features)를 `app_db` 테이블에 저장합니다.

    features는 JSON으로 저장됩니다.
    반환값: 삽입된 레코드의 id.
    """
    global _db_pool
    if _db_pool is None:
        raise HTTPException(status_code=500, detail="DB pool not initialized")

    features_json = json.dumps(features)
    # Prefer inserting summary columns if present
    insert_sql = "INSERT INTO app_db (features, features_mean, features_count) VALUES (%s, %s, %s)"
    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            try:
                await cur.execute(insert_sql, (features_json, None, None))
                await conn.commit()
                last_id = getattr(cur, "lastrowid", None)
                print(f"[DB] insert_input: inserted id={last_id}")
                return last_id
            except Exception:
                # If insert with summary columns fails (older schema), fallback to simple insert
                pass

    # Fallback: try inserting only features
    insert_sql2 = "INSERT INTO app_db (features) VALUES (%s)"
    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            try:
                await cur.execute(insert_sql2, (features_json,))
                await conn.commit()
                last_id = getattr(cur, "lastrowid", None)
                print(f"[DB] insert_input (fallback): inserted id={last_id}")
                return last_id
            except Exception as e:
                print(f"[DB][ERROR] insert_input failed: {e}")
                raise

async def get_moving_average(limit: int = 1000) -> Optional[float]:
    """최근 limit 개 레코드의 전체 feature 값들의 평균을 계산하여 반환합니다.

    Returns None if no records.
    """
    global _db_pool
    if _db_pool is None:
        raise HTTPException(status_code=500, detail="DB pool not initialized")

    select_sql = "SELECT features FROM app_db ORDER BY created_at DESC LIMIT %s"
    total = 0.0
    count = 0
    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(select_sql, (limit,))
            rows = await cur.fetchall()
            for (features_json,) in rows:
                try:
                    features = json.loads(features_json) if isinstance(features_json, str) else features_json
                except Exception:
                    continue
                for v in features:
                    total += float(v)
                    count += 1
    if count == 0:
        return None
    return total / count

async def get_average_since_hours(hours: int = 1) -> Optional[float]:
    """주어진 시간(hours) 이내의 레코드들에 대한 전체 feature 평균을 계산합니다."""
    global _db_pool
    if _db_pool is None:
        raise HTTPException(status_code=500, detail="DB pool not initialized")

    cutoff = datetime.utcnow() - timedelta(hours=hours)
    cutoff_str = cutoff.strftime('%Y-%m-%d %H:%M:%S')
    select_sql = "SELECT features FROM app_db WHERE created_at >= %s"
    total = 0.0
    count = 0
    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(select_sql, (cutoff_str,))
            rows = await cur.fetchall()
            for (features_json,) in rows:
                try:
                    features = json.loads(features_json) if isinstance(features_json, str) else features_json
                except Exception:
                    continue
                for v in features:
                    total += float(v)
                    count += 1
    if count == 0:
        return None
    return total / count

async def update_ksi(correct: bool):
    """Update KSI counters in model_metrics. Stores total and correct counts in JSON-like way.

    We store counts in metric_value_int as combined value: using two rows would be clearer,
    but to keep schema simple we'll store two rows: ksi_total and ksi_correct.
    """
    global _db_pool
    if _db_pool is None:
        raise HTTPException(status_code=500, detail="DB pool not initialized")

    async with _db_pool.acquire() as conn:
        async with conn.cursor() as cur:
            # ensure rows exist
            await cur.execute("INSERT IGNORE INTO model_metrics (metric_name, metric_value_int) VALUES (%s, %s)", ("ksi_total", 0))
            await cur.execute("INSERT IGNORE INTO model_metrics (metric_name, metric_value_int) VALUES (%s, %s)", ("ksi_correct", 0))
            # increment total
            await cur.execute("UPDATE model_metrics SET metric_value_int = metric_value_int + 1 WHERE metric_name = %s", ("ksi_total",))
            if correct:
                await cur.execute("UPDATE model_metrics SET metric_value_int = metric_value_int + 1 WHERE metric_name = %s", ("ksi_correct",))
            await conn.commit()

async def get_ksi() -> dict:
    """Return KSI as dict: {total: int, correct: int, ksi_pct: float}"""
    global _db_pool
    if _db_pool is None:
        raise HTTPException(status_code=500, detail="DB pool not initialized")

    async with _db_pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute("SELECT metric_name, metric_value_int FROM model_metrics WHERE metric_name IN (%s, %s)", ("ksi_total", "ksi_correct"))
            rows = await cur.fetchall()
            total = 0
            correct = 0
            for row in rows:
                if row["metric_name"] == "ksi_total":
                    total = int(row["metric_value_int"] or 0)
                if row["metric_name"] == "ksi_correct":
                    correct = int(row["metric_value_int"] or 0)
            ksi_pct = (correct / total * 100.0) if total > 0 else None
            return {"total": total, "correct": correct, "ksi_pct": ksi_pct}
