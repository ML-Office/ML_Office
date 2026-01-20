import mlflow
import mlflow.sklearn
from mlflow.models.signature import infer_signature
from sklearn.linear_model import LogisticRegression
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, classification_report
import argparse
import logging
from datetime import datetime
import os

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# MLflow Tracking Server 설정
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://3.39.169.116:5000")
mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)


class MLflowTrainer:
    """MLflow를 사용한 Logistic Regression 모델 훈련 클래스"""

    def __init__(self, experiment_name="Default Experiment"):
        self.experiment_name = experiment_name
        mlflow.set_experiment(experiment_name)

    def train_logistic_regression(self, **params):
        """로지스틱 회귀 모델 훈련"""
        logger.info("로지스틱 회귀 모델 훈련 시작")

        with mlflow.start_run(
            run_name=f"LogisticRegression_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        ):
            # 데이터 생성
            X, y = make_classification(
                n_samples=1000,
                n_features=20,
                n_informative=15,
                n_redundant=5,
                random_state=42,
            )
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            )

            # 모델 정의
            model = LogisticRegression(
                random_state=params.get("random_state", 42),
                max_iter=params.get("max_iter", 1000),
            )

            # 파라미터 로깅
            for key, value in params.items():
                mlflow.log_param(key, value)
            mlflow.log_param("model_name", "LogisticRegression")
            mlflow.log_param("train_samples", len(X_train))
            mlflow.log_param("test_samples", len(X_test))

            # 모델 훈련
            model.fit(X_train, y_train)

            # 예측 및 평가
            y_pred = model.predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)

            # 교차 검증
            cv_scores = cross_val_score(model, X_train, y_train, cv=5)
            cv_mean = cv_scores.mean()
            cv_std = cv_scores.std()

            # 메트릭 로깅
            mlflow.log_metric("accuracy", float(accuracy))
            mlflow.log_metric("cv_mean", float(cv_mean))
            mlflow.log_metric("cv_std", float(cv_std))
            for i, s in enumerate(cv_scores):
                mlflow.log_metric(f"cv_score_{i+1}", float(s))

            # 시그니처 추론 & 모델 저장
            signature = infer_signature(X_train, model.predict(X_train))
            mlflow.sklearn.log_model(
                sk_model=model,
                artifact_path="model",
                registered_model_name="Toss_ads",  # Model Registry에 등록
                input_example=X_test[:5],
                signature=signature,
            )

            # 분류 리포트 저장
            report = classification_report(y_test, y_pred, output_dict=True)
            for metric, value in report.items():
                if isinstance(value, dict):
                    for sub_metric, sub_value in value.items():
                        if isinstance(sub_value, (int, float)):
                            mlflow.log_metric(
                                f"{metric}_{sub_metric}", float(sub_value)
                            )

            logger.info(f"모델 정확도: {accuracy:.4f}")
            logger.info(f"교차 검증 평균: {cv_mean:.4f} ± {cv_std:.4f}")

            return model, accuracy

    def list_experiments(self):
        """실험 목록 조회"""
        experiments = mlflow.search_experiments()
        logger.info("\n=== 실험 목록 ===")
        for exp in experiments:
            logger.info(f"실험 ID: {exp.experiment_id}")
            logger.info(f"실험명: {exp.name}")
            logger.info(f"생성일: {exp.creation_time}")
            logger.info("-" * 50)

    def list_runs(self, experiment_name=None):
        """실행 목록 조회"""
        if experiment_name:
            experiment = mlflow.get_experiment_by_name(experiment_name)
            if experiment:
                runs = mlflow.search_runs(experiment_ids=[experiment.experiment_id])
                logger.info(f"\n=== {experiment_name} 실행 목록 ===")
            else:
                logger.error(f"실험을 찾을 수 없습니다: {experiment_name}")
                return
        else:
            runs = mlflow.search_runs()
            logger.info("\n=== 전체 실행 목록 ===")

        if not runs.empty:
            base_cols = ["run_id", "status", "start_time"]
            metric_candidates = ["metrics.accuracy"]
            cols = base_cols + [c for c in metric_candidates if c in runs.columns]
            print(runs[cols].head())
        else:
            logger.info("실행 기록이 없습니다.")


def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(description="MLflow Logistic Regression 훈련 스크립트")
    parser.add_argument("--experiment", type=str, default="MLflow Training", help="실험 이름")
    parser.add_argument("--max_iter", type=int, default=1000, help="최대 반복 횟수")
    parser.add_argument("--random_state", type=int, default=42, help="랜덤 시드")

    args = parser.parse_args()

    try:
        # MLflow 서버 연결 테스트
        logger.info("MLflow Tracking Server 연결 테스트...")
        logger.info(f"서버 주소: {MLFLOW_TRACKING_URI}")

        # 트레이너 초기화
        trainer = MLflowTrainer(args.experiment)

        # 실험 목록 조회
        trainer.list_experiments()

        # Logistic Regression 모델 훈련
        model, score = trainer.train_logistic_regression(
            max_iter=args.max_iter,
            random_state=args.random_state,
        )

        # 실행 목록 조회
        trainer.list_runs(args.experiment)

        logger.info(f"\n✅ 훈련 완료! MLflow UI에서 확인: {MLFLOW_TRACKING_URI}")

    except Exception as e:
        logger.error(f"❌ 오류 발생: {e}")
        logger.error("MLflow 서버가 실행 중인지 확인하세요.")


if __name__ == "__main__":
    main()

