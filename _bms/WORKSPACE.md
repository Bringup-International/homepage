# BRINGUP Google Workspace 운영 전환

2026년 12월 17일 기준. 기존 도메인과 메일을 유지한다. 개발용 start.cmd는 로컬 SQLite와 파일 메일을 사용한다. 실메일, 실제 회원 정보, 운영 비밀번호를 테스트에 사용하지 않는다. 공개 정적 사이트에 서버 폴더나 인증 파일을 올리지 않는다.

## 역할별 흐름

- 일반 회원은 기존 이메일과 비밀번호로 가입 및 인증한다. 회원번호, 동의, 기부 원장, 영수증 PDF와 감사 기록은 Django 데이터베이스에서 관리한다. 봉사 신청 내역의 Google 캘린더 링크는 행사명과 시간만 전달한다. 종료 시각은 임시로 시작 후 한 시간이며 저장 전에 수정할 수 있다.
- 직원은 로그인 화면 또는 /admin/login/에서 Google Workspace를 선택한다. 조직 이메일 인증, hd 도메인, sub 고유번호, 활성 상태, BMS 직원 권한을 모두 확인한다. 새 계정 생성이나 역할 승격은 자동으로 일어나지 않는다. 직원 로그인에는 회원용 비밀번호를 허용하지 않는다. 관리자 콘솔에서 직원 2단계 인증을 강제하고 퇴직자는 BMS 계정도 즉시 비활성화한다.
- 발신 전용 계정은 가입 인증, 환영, 이메일 변경 인증, 문의 전달에 사용한다. contact@bringupus.org 문의 수신 경로를 확인한다. 대량 메일과 자동 영수증 발송은 활성화하지 않는다.
- 재무 담당자는 /reports에서 기간 조회 후 Google Sheets 저장을 누른다. 매번 재무 계정의 내 드라이브에 새 파일이 생긴다. 기금, 연도, 방식, 금액만 전달한다. 자동 공유되지 않으므로 파일 접근 권한은 해당 소유자가 별도로 관리한다. 저장 실패 시 중복 생성 방지를 위해 해당 드라이브를 먼저 확인한다. 권한은 portal.export_summary이다.

## Google 관리자 준비

1. 조직 소유의 별도 스테이징 프로젝트에서 Gmail API와 Google Sheets API를 활성화한다. Cloud SQL, Cloud Run, Artifact Registry, Secret Manager에 대한 예산과 리전을 검토한다. 기존 MX 레코드를 유지한다.
2. 내부용 OAuth 웹 클라이언트에 https://호스트명/workspace/callback 을 등록한다. 직원 이메일과 검증된 Google 계정의 sub를 대조해 허용 목록을 작성한다. 사용자 화면에 입력한 값으로 매핑을 생성하지 않는다.
3. 발신 및 보고용으로 각각 별도 데스크톱 OAuth 클라이언트를 준비한다. 신뢰할 수 있는 관리자 PC에서 _bms 폴더를 열고 아래 명령을 실행한다. 파일은 저장소 밖에 두고 권한을 제한한다. 발신 계정은 별칭 대신 실제 사서함으로 승인한다.

```powershell
.\.venv\Scripts\python.exe manage.py workspace_consent gmail C:\private\gmail-client.json
.\.venv\Scripts\python.exe manage.py workspace_consent sheets C:\private\reports-client.json
```

각 동의 범위는 gmail.send 및 drive.file이다. 생성되는 gmail-credentials.json과 sheets-credentials.json에는 갱신 토큰이 있다. Secret Manager에 별도 보관해 런타임에 각기 다른 디렉터리에 읽기 전용으로 마운트한다. 원본 클라이언트 파일과 자격 증명을 이메일, 채팅, 이미지, Git에 넣지 않는다.

## Cloud Run 스테이징

저장소 루트에서 Docker BuildKit으로 `docker build -f _bms/Dockerfile -t bringup-stage .` 실행. 실제 빌드 전 Dockerfile.dockerignore 허용 목록을 검토한다. 업로드는 빌드한 이미지만 사용한다. Cloud Run 서비스와 관리용 Job에 동일 이미지 및 Cloud SQL 연결을 설정한다. 서비스 계정에는 해당 인스턴스 연결과 필요한 개별 비밀 읽기 권한만 부여한다.

| 설정 | 입력 |
|---|---|
| BMS_HOST | 공개 호스트 한 개. 스킴과 경로 제외 |
| BMS_SECRET | 환경별 고정 난수 50자 이상, 비밀로 주입 |
| CLOUD_SQL_INSTANCE | 프로젝트:리전:인스턴스 |
| PGDATABASE, PGUSER, PGPASSWORD | 전용 PostgreSQL DB와 계정, 비밀번호는 Secret Manager |
| WORKSPACE_DOMAIN | 기본 bringupus.org |
| GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET | 웹 OAuth 클라이언트 정보 |
| WORKSPACE_STAFF | JSON 객체. 키는 Google sub 문자열, 값은 소문자 직원 이메일 |
| GMAIL_USER, GMAIL_CREDENTIALS | 발신 주소와 마운트된 인증 JSON 경로 |
| SHEETS_CREDENTIALS | 재무 계정의 인증 JSON 경로. 생략 시 내보내기 숨김 |

운영 설정은 workspace_settings.py에 있다. 컨테이너에서 순서대로 관리 명령을 실행한다.

```text
python manage.py check --deploy
python manage.py migrate --noinput
python manage.py createcachetable
python manage.py setup_finance_roles
```

첫 관리자 계정은 격리된 관리 환경에서 createsuperuser로 만들고 승인된 Google 계정의 이메일과 정확히 일치시킨다. 역할 그룹은 자동 배정하지 않는다. 기존 실제 자료 이전 시 별도 승인 후 암호화 백업과 복원 검증을 먼저 하고 회원 수, 확정 금액, 영수증 및 감사 이력을 전후 대조한다. 데모 데이터는 이전하지 않는다.

## 검증과 전환 조건

- Windows 개발 환경은 requirements-dev.txt 설치 후 `python manage.py test` 및 `python test_postgres.py`로 확인한다. 두 번째 명령은 임시 PostgreSQL을 사용하고 SQLite 전용 스냅샷 검사를 제외한다. 개발 검사는 Google 요청을 대체한다.
- 정식 전환 전에 HTTPS 프록시, 도메인, OAuth 리디렉션, 로그 내 인증 코드와 개인정보 마스킹, 요청 제한을 검증한다. 프록시가 사용자 제공 헤더를 제거하도록 설정한다. 현재 REMOTE_ADDR 기반 제한이 Cloud Run 프록시 주소를 공유하는지 확인하고 필요시 신뢰 경계에서 제한한다. 모든 서브도메인 검증 전 HSTS 하위 도메인 및 preload는 보류한다.
- 테스트용 조직 계정으로 발송과 회신, 철회된 접근 권한, Sheets 파일 소유자와 공유 범위, CSV 미리보기 및 결재 분리, 백업 복구를 확인한다. Cloud SQL 자동 백업 및 시점 복구를 설정하고 독립 환경에서 복원 훈련을 한다. local_snapshot은 PostgreSQL에서 차단된다.
- 이용약관과 개인정보 안내 초안, 테스트 전용 문구, 영수증 발급 기준 및 세무 검토를 마친 후에만 공개 전환한다. 기존 사이트와 이전 리비전, 변경 전 DNS 값을 보존하고 오류 시 신규 쓰기를 중지한 후 이전 리비전으로 복귀한다. DB 복원 전 전환 후 거래를 별도로 대조한다.
