# 브랜치 및 태그 사용법 (Branch & Tag Usage Guide)

이 문서는 프로젝트에서 자주 사용하는 Git 브랜치 및 태그 관련 명령어 사용법을 정리합니다.

## 1. 브랜치 (Branches)

### 목록 확인
```bash
# 로컬 브랜치 목록
git branch

# 원격 브랜치까지 모두 확인
git branch -a
```

### 생성 및 이동
```bash
# 새로운 브랜치 생성
git branch feature/new-login

# 브랜치 이동
git checkout feature/new-login

# (권장) 생성과 동시에 이동
git checkout -b feature/new-login
```

### 작업 내용 푸시 (Push)
```bash
# 현재 브랜치를 원격 저장소에 업로드
git push origin feature/new-login
```

### 브랜치 병합 (Merge)
```bash
# 1. main 브랜치로 이동
git checkout main

# 2. 변경사항 가져오기 (최신 상태 유지)
git pull origin main

# 3. feature 브랜치를 main에 병합
git merge feature/new-login
```

### 브랜치 삭제
```bash
# 로컬 브랜치 삭제 (병합된 경우)
git branch -d feature/new-login

# 로컬 브랜치 강제 삭제 (병합 안된 경우)
git branch -D feature/new-login

# 원격 브랜치 삭제
git push origin --delete feature/new-login
```

---

## 2. 태그 (Tags)

태그는 특정 시점(배포 버전 등)을 기록하기 위해 사용합니다.

### 태그 생성 (Annotated Tag 권장)
```bash
# v1.0.0 태그 생성과 메시지 작성
git tag -a v1.0.0 -m "Release version 1.0.0"
```

### 태그 확인
```bash
# 태그 목록 조회
git tag

# 특정 태그 상세 정보 확인
git show v1.0.0
```

### 태그 푸시
```bash
# 특정 태그 하나만 공유
git push origin v1.0.0

# 모든 태그 한꺼번에 공유
git push origin --tags
```

### 태그 삭제
```bash
# 로컬 태그 삭제
git tag -d v1.0.0

# 원격 태그 삭제
git push origin --delete v1.0.0
```

## 3. 상황별 시나리오

### 기능 개발 시작하기
1. `develop` 브랜치에서 최신 상태 확인:
   ```bash
   git checkout develop
   git pull origin develop
   ```
2. 작업 브랜치 생성:
   ```bash
   git checkout -b feature/my-feature
   ```

### 핫픽스 진행하기
1. `main` 브랜치에서 최신 상태 확인:
   ```bash
   git checkout main
   git pull origin main
   ```
2. 핫픽스 브랜치 생성:
   ```bash
   git checkout -b hotfix/critical-bug
   ```
3. 수정 후 배포 및 태깅:
   ```bash
   # (수정 완료 후 커밋)
   git checkout main
   git merge hotfix/critical-bug
   git tag -a v1.0.1 -m "Fix critical bug"
   git push origin main --tags
   ```
