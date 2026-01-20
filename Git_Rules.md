# Git 규칙 및 워크플로우 (Git Rules & Workflow)

이 문서는 프로젝트의 Git 브랜치 전략, 커밋 메시지 컨벤션, Pull Request 규칙을 정의합니다.

## 1. 브랜치 전략 (Branching Strategy)

우리는 **Git-flow** 기반의 전략을 따릅니다.

*   `main`: 배포 가능한 상태의 코드를 유지합니다. (Production)
*   `develop`: 다음 버전을 위한 개발이 진행되는 브랜치입니다. (Development)
*   `feature/*`: 새로운 기능을 개발할 때 사용합니다. (예: `feature/login-page`)
*   `fix/*`: 버그를 수정할 때 사용합니다. (예: `fix/header-layout`)
*   `hotfix/*`: 운영 환경(`main`)에서 발생한 긴급한 문제를 수정할 때 사용합니다.

### 작업 흐름
1. `develop` 브랜치에서 새로운 `feature` 브랜치를 생성합니다.
2. 기능 개발을 완료하고 커밋합니다.
3. `develop` 브랜치로 Pull Request (PR)를 보냅니다.
4. 코드 리뷰 후 `develop`에 병합(Merge)됩니다.

## 2. 커밋 메시지 컨벤션 (Commit Message Convention)

명관하고 일관된 커밋 기록을 위해 **Conventional Commits**를 따릅니다.

`형식: <타입>: <설명>`

### 타입 (Type)
*   `feat`: 새로운 기능 추가
*   `fix`: 버그 수정
*   `docs`: 문서 수정
*   `style`: 코드 포맷팅, 세미콜론 누락 등 (비즈니스 로직 변경 없음)
*   `refactor`: 코드 리팩토링 (기능 변경 없음)
*   `test`: 테스트 코드 추가/수정
*   `chore`: 빌드 태스크 업데이트, 패키지 매니저 설정 등

### 예시
*   `feat: 사용자 로그인 API 구현`
*   `fix: 메인 페이지 이미지 로딩 에러 수정`
*   `docs: README.md 설치 방법 업데이트`

## 3. Pull Request (PR) 규칙

*   PR 제목은 커밋 메시지 컨벤션과 동일하게 작성합니다.
*   PR 내용에는 변경 사항에 대한 명확한 설명을 포함해야 합니다.
*   가능하면 스크린샷이나 테스트 결과를 첨부합니다.
*   최소 1명 이상의 리뷰어 승인을 받아야 병합할 수 있습니다.
