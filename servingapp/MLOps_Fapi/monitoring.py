from prometheus_client import Gauge
from prometheus_fastapi_instrumentator import Instrumentator

# Prometheus 지표 정의 및 Instrumentator 초기화는 이 파일에만 둡니다.
training_feature_mean = Gauge('training_feature_mean', 'Mean of training feature')
serving_feature_mean = Gauge('serving_feature_mean', 'Mean of serving feature')
serving_moving_mean = Gauge('serving_moving_mean', 'Moving mean of serving feature (recent N or time window)')
serving_week_mean = Gauge('serving_week_mean', 'Mean of serving features in last week')
serving_month_mean = Gauge('serving_month_mean', 'Mean of serving features in last month')
feature_skew = Gauge('feature_skew', 'Skew between training and serving features')
data_drift_week_vs_month = Gauge('data_drift_week_vs_month', 'Absolute difference between week and month means')

instrumentator = Instrumentator()

def init_monitoring(app):
    """Instrument FastAPI app and expose /metrics endpoint."""
    instrumentator.instrument(app)
    instrumentator.expose(app, endpoint="/metrics")

def set_training_mean(value):
    training_feature_mean.set(value)

def set_serving_mean(value):
    serving_feature_mean.set(value)

def set_serving_moving_mean(value):
    serving_moving_mean.set(value)

def set_serving_week_mean(value):
    serving_week_mean.set(value)

def set_serving_month_mean(value):
    serving_month_mean.set(value)

def set_feature_skew(value):
    feature_skew.set(value)

def set_data_drift_week_vs_month(value):
    data_drift_week_vs_month.set(value)

