import mlflow
import mlflow.sklearn
from mlflow.models.signature import infer_signature
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.datasets import make_classification, make_regression
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import accuracy_score, mean_squared_error, r2_score
import argparse
import logging
from datetime import datetime
import os
import bentoml

# ------------------------------
# 로깅 및 환경설정
# ------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://3.39.169.116:5000")
mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)

os.environ['MLFLOW_S3_ENDPOINT_URL'] = os.getenv('MLFLOW_S3_ENDPOINT_URL', 'http://3.39.169.116:9000')
os.environ['AWS_ACCESS_KEY_ID'] = os.getenv('AWS_ACCESS_KEY_ID', 'your-access-key')
os.environ['AWS_SECRET_ACCESS_KEY'] = os.getenv('AWS_SECRET_ACCESS_KEY', 'your-secret-key')


# ------------------------------
# Trainer 클래스 정의
# ------------------------------
class MLflowTrainer:
    """MLflow + BentoML RandomForest 모델 훈련 클래스"""

    def __init__(self, experiment_name="Default Experiment", save_to_bentoml=True):
        self.experiment_name = experiment_name
        self.save_to_bentoml = save_to_bentoml
        mlflow.set_experiment(experiment_name)
        logger.info(f"Experiment set to: {experiment_name}")

    def train_classifier(self, n_samples=1000, **model_params):
        """RandomForest 분류 모델 훈련"""
        logger.info("Training RandomForest classifier...")

        X, y = make_classification(
            n_samples=n_samples, n_features=20,
            n_informative=15, n_redundant=5, random_state=42
        )
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = RandomForestClassifier(**model_params)

        with mlflow.start_run(run_name=f"random_forest_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
            model.fit(X_train, y_train)

            y_pred = model.predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)
            cv_scores = cross_val_score(model, X_train, y_train, cv=5)

            mlflow.log_param("model_type", "random_forest")
            mlflow.log_param("n_samples", n_samples)
            mlflow.log_params(model_params)
            mlflow.log_metric("accuracy", accuracy)
            mlflow.log_metric("cv_mean", cv_scores.mean())
            mlflow.log_metric("cv_std", cv_scores.std())

            signature = infer_signature(X_train, model.predict(X_train))
            model_info = mlflow.sklearn.log_model(
                model, "model",
                signature=signature,
                registered_model_name="random_forest_classifier"
            )

            logger.info(f"Model logged to MLflow with accuracy: {accuracy:.4f}")
            logger.info(f"Model URI: {model_info.model_uri}")

            if self.save_to_bentoml:
                self._save_to_bentoml(
                    model=model,
                    model_name="random_forest_classifier",
                    metadata={
                        "accuracy": accuracy,
                        "cv_mean": cv_scores.mean(),
                        "task": "classification",
                        "mlflow_run_id": mlflow.active_run().info.run_id,
                        "mlflow_model_uri": model_info.model_uri,
                    }
                )

            return model, accuracy

    def train_regressor(self, n_samples=1000, **model_params):
        """RandomForest 회귀 모델 훈련"""
        logger.info("Training RandomForest regressor...")

        X, y = make_regression(
            n_samples=n_samples, n_features=20,
            n_informative=15, noise=10, random_state=42
        )
        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )

        model = RandomForestRegressor(**model_params)

        with mlflow.start_run(run_name=f"random_forest_reg_{datetime.now().strftime('%Y%m%d_%H%M%S')}"):
            model.fit(X_train, y_train)
            y_pred = model.predict(X_test)
            mse = mean_squared_error(y_test, y_pred)
            r2 = r2_score(y_test, y_pred)

            mlflow.log_param("model_type", "random_forest")
            mlflow.log_param("n_samples", n_samples)
            mlflow.log_params(model_params)
            mlflow.log_metric("mse", mse)
            mlflow.log_metric("r2_score", r2)

            signature = infer_signature(X_train, model.predict(X_train))
            model_info = mlflow.sklearn.log_model(
                model, "model",
                signature=signature,
                registered_model_name="random_forest_regressor"
            )

            logger.info(f"Model logged to MLflow with R2: {r2:.4f}")
            logger.info(f"Model URI: {model_info.model_uri}")

            if self.save_to_bentoml:
                self._save_to_bentoml(
                    model=model,
                    model_name="random_forest_regressor",
                    metadata={
                        "mse": mse,
                        "r2_score": r2,
                        "task": "regression",
                        "mlflow_run_id": mlflow.active_run().info.run_id,
                        "mlflow_model_uri": model_info.model_uri,
                    }
                )

            return model, r2

    def _save_to_bentoml(self, model, model_name, metadata=None):
        """BentoML에 모델 저장"""
        try:
            logger.info(f"Saving model to BentoML: {model_name}")
            saved_model = bentoml.sklearn.save_model(
                model_name,
                model,
                signatures={"predict": {"batchable": True, "batch_dim": 0}},
                metadata=metadata or {},
                labels={
                    "framework": "sklearn",
                    "source": "mlflow",
                    "timestamp": datetime.now().isoformat(),
                },
            )
            logger.info(f"✅ Model saved to BentoML! Tag: {saved_model.tag}")
            return saved_model

        except Exception as e:
            logger.error(f"❌ Failed to save model to BentoML: {str(e)}")
            raise


# ------------------------------
# main 함수
# ------------------------------
def main():
    parser = argparse.ArgumentParser(description="Train RandomForest models with MLflow and BentoML")
    parser.add_argument("--task", type=str, default="classification", choices=["classification", "regression"])
    parser.add_argument("--experiment-name", type=str, default="ML_Experiments")
    parser.add_argument("--n-samples", type=int, default=1000)
    parser.add_argument("--n-estimators", type=int, default=100)
    parser.add_argument("--max-depth", type=int, default=None)
    parser.add_argument("--no-bentoml", action="store_true")

    args = parser.parse_args()

    model_params = {"n_estimators": args.n_estimators}
    if args.max_depth:
        model_params["max_depth"] = args.max_depth

    trainer = MLflowTrainer(
        experiment_name=args.experiment_name,
        save_to_bentoml=not args.no_bentoml
    )

    if args.task == "classification":
        model, score = trainer.train_classifier(n_samples=args.n_samples, **model_params)
        logger.info(f"Final Accuracy: {score:.4f}")
    else:
        model, score = trainer.train_regressor(n_samples=args.n_samples, **model_params)
        logger.info(f"Final R2 Score: {score:.4f}")

    if not args.no_bentoml:
        logger.info("\n📋 BentoML Models:")
        os.system("bentoml models list")


if __name__ == "__main__":
    main()

