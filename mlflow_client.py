# MLflow Tracking Server 클라이언트 관리 도구
# AWS Lightsail 인스턴스 (3.39.169.116:5000)에 연결하여 실험 조회 및 관리

import mlflow
import pandas as pd
import argparse
import logging
from datetime import datetime

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# MLflow Tracking Server 설정
MLFLOW_TRACKING_URI = "http://3.39.169.116:5000"
mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)

class MLflowClient:
    """MLflow 클라이언트 클래스"""
    
    def __init__(self):
        self.tracking_uri = MLFLOW_TRACKING_URI
        
    def test_connection(self):
        """MLflow 서버 연결 테스트"""
        try:
            experiments = mlflow.search_experiments()
            logger.info(f"✅ MLflow 서버 연결 성공: {self.tracking_uri}")
            logger.info(f"총 실험 개수: {len(experiments)}")
            return True
        except Exception as e:
            logger.error(f"❌ MLflow 서버 연결 실패: {e}")
            return False
    
    def list_experiments(self):
        """실험 목록 조회"""
        try:
            experiments = mlflow.search_experiments()
            logger.info("\n=== 실험 목록 ===")
            for exp in experiments:
                logger.info(f"실험 ID: {exp.experiment_id}")
                logger.info(f"실험명: {exp.name}")
                logger.info(f"생성일: {exp.creation_time}")
                logger.info(f"아티팩트 위치: {exp.artifact_location}")
                logger.info("-" * 50)
            return experiments
        except Exception as e:
            logger.error(f"실험 목록 조회 실패: {e}")
            return []
    
    def list_runs(self, experiment_name=None, limit=10):
        """실행 목록 조회"""
        try:
            if experiment_name:
                experiment = mlflow.get_experiment_by_name(experiment_name)
                if experiment:
                    runs = mlflow.search_runs(experiment_ids=[experiment.experiment_id], max_results=limit)
                    logger.info(f"\n=== {experiment_name} 실행 목록 (최대 {limit}개) ===")
                else:
                    logger.error(f"실험을 찾을 수 없습니다: {experiment_name}")
                    return pd.DataFrame()
            else:
                runs = mlflow.search_runs(max_results=limit)
                logger.info(f"\n=== 전체 실행 목록 (최대 {limit}개) ===")
            
            if not runs.empty:
                # 주요 컬럼만 표시
                display_cols = ['run_id', 'status', 'start_time', 'end_time']
                metric_cols = [col for col in runs.columns if col.startswith('metrics.')]
                param_cols = [col for col in runs.columns if col.startswith('params.')]
                
                display_cols.extend(metric_cols[:3])  # 최대 3개 메트릭만 표시
                display_cols.extend(param_cols[:3])   # 최대 3개 파라미터만 표시
                
                available_cols = [col for col in display_cols if col in runs.columns]
                print(runs[available_cols].head())
            else:
                logger.info("실행 기록이 없습니다.")
            
            return runs
        except Exception as e:
            logger.error(f"실행 목록 조회 실패: {e}")
            return pd.DataFrame()
    
    def get_experiment_details(self, experiment_name):
        """특정 실험 상세 정보 조회"""
        try:
            experiment = mlflow.get_experiment_by_name(experiment_name)
            if experiment:
                logger.info(f"\n=== {experiment_name} 실험 상세 정보 ===")
                logger.info(f"실험 ID: {experiment.experiment_id}")
                logger.info(f"실험명: {experiment.name}")
                logger.info(f"생성일: {experiment.creation_time}")
                logger.info(f"아티팩트 위치: {experiment.artifact_location}")
                logger.info(f"생명주기 단계: {experiment.lifecycle_stage}")
                return experiment
            else:
                logger.error(f"실험을 찾을 수 없습니다: {experiment_name}")
                return None
        except Exception as e:
            logger.error(f"실험 상세 정보 조회 실패: {e}")
            return None
    
    def get_run_details(self, run_id):
        """특정 실행 상세 정보 조회"""
        try:
            run = mlflow.get_run(run_id)
            logger.info(f"\n=== 실행 {run_id} 상세 정보 ===")
            logger.info(f"실행 ID: {run.info.run_id}")
            logger.info(f"상태: {run.info.status}")
            logger.info(f"시작 시간: {run.info.start_time}")
            logger.info(f"종료 시간: {run.info.end_time}")
            logger.info(f"실험 ID: {run.info.experiment_id}")
            
            if run.data.params:
                logger.info("\n파라미터:")
                for key, value in run.data.params.items():
                    logger.info(f"  {key}: {value}")
            
            if run.data.metrics:
                logger.info("\n메트릭:")
                for key, value in run.data.metrics.items():
                    logger.info(f"  {key}: {value}")
            
            return run
        except Exception as e:
            logger.error(f"실행 상세 정보 조회 실패: {e}")
            return None
       
   
    mlflow server \
  --backend-store-uri mysql+pymysql://mlflow:<PW>@<HOST>:3306/mlflow \
  --default-artifact-root s3://bucket/mlflow-artifacts \
  --host 0.0.0.0 --port 5000

    def compare_runs(self, run_ids):
        """여러 실행 비교"""
        try:
            runs_data = []
            for run_id in run_ids:
                run = mlflow.get_run(run_id)
                run_data = {
                    'run_id': run_id,
                    'status': run.info.status,
                    'start_time': run.info.start_time
                }
                run_data.update(run.data.params)
                run_data.update(run.data.metrics)
                runs_data.append(run_data)
            
            comparison_df = pd.DataFrame(runs_data)
            logger.info(f"\n=== 실행 비교 ({len(run_ids)}개) ===")
            print(comparison_df)
            return comparison_df
        except Exception as e:
            logger.error(f"실행 비교 실패: {e}")
            return pd.DataFrame()
    
    def download_model(self, run_id, model_name="model", download_path="./models"):
        """모델 다운로드"""
        try:
            import os
            os.makedirs(download_path, exist_ok=True)
            
            model_uri = f"runs:/{run_id}/{model_name}"
            local_path = mlflow.sklearn.load_model(model_uri)
            
            logger.info(f"모델 다운로드 완료: {model_uri}")
            logger.info(f"로컬 경로: {local_path}")
            return local_path
        except Exception as e:
            logger.error(f"모델 다운로드 실패: {e}")
            return None

def main():
    """메인 함수"""
    parser = argparse.ArgumentParser(description='MLflow 클라이언트 관리 도구')
    parser.add_argument('--action', type=str, default='test', 
                       choices=['test', 'list_experiments', 'list_runs', 'experiment_details', 'run_details', 'compare'],
                       help='실행할 작업')
    parser.add_argument('--experiment', type=str, help='실험 이름')
    parser.add_argument('--run_id', type=str, help='실행 ID')
    parser.add_argument('--run_ids', type=str, nargs='+', help='비교할 실행 ID들')
    parser.add_argument('--limit', type=int, default=10, help='조회할 실행 개수')
    
    args = parser.parse_args()
    
    # 클라이언트 초기화
    client = MLflowClient()
    
    try:
        if args.action == 'test':
            client.test_connection()
            
        elif args.action == 'list_experiments':
            client.list_experiments()
            
        elif args.action == 'list_runs':
            client.list_runs(args.experiment, args.limit)
            
        elif args.action == 'experiment_details':
            if args.experiment:
                client.get_experiment_details(args.experiment)
            else:
                logger.error("실험 이름을 지정해주세요: --experiment <name>")
                
        elif args.action == 'run_details':
            if args.run_id:
                client.get_run_details(args.run_id)
            else:
                logger.error("실행 ID를 지정해주세요: --run_id <id>")
                
        elif args.action == 'compare':
            if args.run_ids and len(args.run_ids) >= 2:
                client.compare_runs(args.run_ids)
            else:
                logger.error("비교할 실행 ID를 2개 이상 지정해주세요: --run_ids <id1> <id2> ...")
        
        logger.info(f"\n✅ 작업 완료! MLflow UI에서 확인: {MLFLOW_TRACKING_URI}")
        
    except Exception as e:
        logger.error(f"❌ 오류 발생: {e}")

if __name__ == "__main__":
    main()
