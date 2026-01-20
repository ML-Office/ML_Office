import bentoml
import numpy as np
from bentoml.io import JSON
from pydantic import BaseModel

class InputData(BaseModel):
    features: list[float]

class OutputData(BaseModel):
    prediction: int

# 모델 가져오기
model_ref = bentoml.sklearn.get("random_forest_classifier:latest")

# Runner 생성
iris_clf_runner = model_ref.to_runner()

# Service 생성
svc = bentoml.Service("rf_service", runners=[iris_clf_runner])

@svc.api(input=JSON(pydantic_model=InputData), output=JSON(pydantic_model=OutputData))
def predict(data: InputData) -> OutputData:
    # ✅ 올바른 reshape: (1, 20)
    X = np.array(data.features, dtype=float).reshape(1, -1)
    result = iris_clf_runner.predict.run(X)
    prediction = int(result[0])
    return OutputData(prediction=prediction)

