from fastapi.responses import HTMLResponse
from fastapi import FastAPI, HTTPException, Request
import httpx
import json
import numpy as np
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import MLOps_Fapi.monitoring as monitoring
from MLOps_Fapi.schema import PredictRequest
import MLOps_Fapi.db as db
from MLOps_Fapi.utils import validate_and_prepare_features

app = FastAPI()

# 정적 파일(css/js)과 템플릿 연결
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

BENTOML_URL = "http://localhost:4000"

# -----------------------------
# Instrumentator 설정
# -----------------------------
# Initialize monitoring (register instrumentator and /metrics endpoint)
monitoring.init_monitoring(app)



# -----------------------------
# 훈련 데이터 예시 (20개)
training_features = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0,
                     1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0]
training_mean = np.mean(training_features)
training_std = np.std(training_features)

# Prometheus 지표는 monitoring.py로 분리되었습니다.
# FastAPI에서 훈련 데이터 평균 설정 (monitoring 모듈 사용)
monitoring.set_training_mean(training_mean)
db.register_db(app)

@app.get("/", response_class=HTMLResponse)
async def read_home(request: Request):
    # 템플릿 파일 home.html이 templates 폴더 안에 있는지 확인
    ksi_info = None
    try:
        ksi_info = await db.get_ksi()
    except Exception as e:
        print(f"Failed to fetch KSI info: {e}")
    # pass ksi_pct (or None) to template
    ksi_pct = None
    if ksi_info and ksi_info.get("ksi_pct") is not None:
        ksi_pct = f"{ksi_info['ksi_pct']:.2f}%"
    return templates.TemplateResponse("home.html", {"request": request, "ksi_pct": ksi_pct})


# -----------------------------
# Helper: BentoML 예측 처리
# -----------------------------
async def get_prediction_from_bentoml(features: list[float]):
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{BENTOML_URL}/predict",
                json={"features": features},
                timeout=10.0
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail=f"BentoML server error: {e}")

# -----------------------------
# /predict Endpoint
# -----------------------------
@app.post("/predict")
async def predict(request: PredictRequest):
    result_json = await get_prediction_from_bentoml(request.features)
    prediction = result_json.get("prediction", "N/A")

    # Validate and prepare features, compute summary stats
    try:
        clean_features, summary = validate_and_prepare_features(request.features)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    serving_mean = summary.get("mean")
    monitoring.set_serving_mean(serving_mean)

    # 입력 데이터를 DB에 저장 (app_db 테이블) — try to store summary columns too
    inserted_id = None
    try:
        inserted_id = await db.insert_input(clean_features)
    except Exception as e:
        # DB 에러는 예측 흐름을 막지 않도록 로그만 남깁니다.
        print(f"Failed to insert input into DB: {e}")

    # -----------------------------
    # 이동 평균(Moving Average)을 DB에서 계산하여 스큐를 판단
    # 우선 최근 N개(예: 1000)의 전체 값들의 평균을 사용
    # -----------------------------
    moving_avg = None
    try:
        moving_avg = await db.get_moving_average(limit=10)
    except Exception as e:
        print(f"Failed to compute moving average from DB: {e}")

    if moving_avg is not None:
        monitoring.set_serving_moving_mean(moving_avg)
        skew = abs(training_mean - moving_avg)
        monitoring.set_feature_skew(skew)
    else:
        # fallback to instant serving_mean
        skew = abs(training_mean - serving_mean)
        monitoring.set_feature_skew(skew)

    # -----------------------------
    # 시간기반 드리프트: 지난 8시간 vs 지난 1일 평균 비교
    # -----------------------------
    try:
        week_avg = await db.get_average_since_hours(24 * 0.33)
        month_avg = await db.get_average_since_hours(24 * 1)
        if week_avg is not None:
            monitoring.set_serving_week_mean(week_avg)
        if month_avg is not None:
            monitoring.set_serving_month_mean(month_avg)
        if week_avg is not None and month_avg is not None:
            drift = abs(week_avg - month_avg)
            monitoring.set_data_drift_week_vs_month(drift)
    except Exception as e:
        print(f"Failed to compute time-based averages for drift: {e}")

    if skew > 0.1:  # 예시 threshold 값
        print(f"Warning: Serving skew detected! Skew value: {skew}")

    # Include inserted_id in response for quick verification (can be removed later)
    return {"status": "ok", "prediction": prediction, "inserted_id": inserted_id}

# -----------------------------
# /users/{user_id}/recommendation Endpoint
# -----------------------------
@app.get("/users/{user_id}/recommendation")
async def get_recommendation(user_id: int):
    user_data = await db.get_user_from_db(user_id)

    # DB에서 JSON 문자열로 읽히는 features 변환
    try:
        features = json.loads(user_data["features"]) if isinstance(user_data["features"], str) else user_data["features"]
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid feature format in DB")

    result_json = await get_prediction_from_bentoml(features)
    recommendation = result_json.get("prediction", "N/A")

    return {"user_id": user_id, "recommendation": recommendation}


@app.post("/ksi/update")
async def ksi_update(payload: dict):
    """Endpoint for updating KSI counters. Payload: {"correct": true|false}"""
    correct = bool(payload.get("correct", False))
    try:
        await db.update_ksi(correct)
        ksi = await db.get_ksi()
        return {"status": "ok", "ksi": ksi, "ksi_pct": ksi.get("ksi_pct")}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/ksi")
async def ksi_get():
    try:
        ksi = await db.get_ksi()
        return {"status": "ok", "ksi": ksi}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

