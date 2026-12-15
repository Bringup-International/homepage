# BRINGUP 로컬 통합 환경

공개 사이트 원본은 상위 폴더에 있습니다. _bms는 로컬 개발 서버이며 운영 서비스로 배포하지 마세요. 공개 배포 산출물에는 HTML, CSS, JS 및 이미지 파일만 포함합니다. Django 5.2와 SQLite로 가입부터 대사까지 외부 계정 없이 검증합니다. PostgreSQL 전환은 운영 준비 단계에 남아 있습니다.

## 실행
Python 3.12, Chrome이 설치된 Linux에서 이 디렉터리 기준으로 실행합니다.

```sh
python3 -m venv /tmp/bringup-env
source /tmp/bringup-env/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000 --insecure --noreload
```

--insecure는 로컬 관리자 CSS용입니다. 로컬 주소 이외에는 사용하지 마세요. 비밀값 BMS_SECRET을 설정하지 않으면 재시작 시 인증 링크 및 세션이 만료됩니다. BMS_DATA 기본값은 ~/.bringup-local이며 공개 저장소 안에는 둘 수 없습니다. 테스트 계정과 가상 거래만 사용합니다. SMTP 미설정 시 mail 하위 폴더에서 가입 인증 URL을 확인합니다. 메일 파일과 데이터베이스는 비공개로 보관합니다.

## 업무 시나리오
1. /signup 가입 후 인증 링크를 열고 확인합니다. /member-login 아이디는 이메일입니다. /dashboard에서 신고 금액과 기부 목적을 입력합니다. 메모용 회원번호와 참조코드를 함께 복사합니다.
2. /admin/에서 회원 없이 Donors 및 Claims를 수동 등록할 수도 있습니다. CSV는 입금 완료된 USD 기부 거래만 전처리하여 /import로 가져옵니다. 원본 은행 내역, 정산 중복분, 환불, 계좌번호는 업로드하지 않습니다.

```csv
source,external,date,amount,method,memo
demo-bank,txn001,2026-12-31,12.34,Zelle,BU-000001 G-0123456789AB
```

3. 거래 원본과 외부 거래 ID 조합이 같으면 중복으로 처리하고 다른 값이 있으면 파일 전체를 거부합니다. 메모가 정확히 일치해도 담당자의 확인 전에는 확정되지 않습니다. Entries에서 후보를 검토한 뒤 Confirm selected payments로 확인합니다. 금액이나 방식이 다르면 연결할 수 없습니다.
4. 확인한 항목을 선택하고 Approve PDF drafts를 실행합니다. 선택한 거래를 후원자·연도별로 묶습니다. 연간 명세는 해당 연도 전체를 선택해야 합니다. Receipts에서 취소 후 다시 생성할 수 있으며 발급 이력이 남습니다. 세금 신고용 발급은 비활성 상태입니다. /summary는 확정분을 집계한 CSV입니다.
5. Events 등록 후 회원이 신청하면 Volunteers에서 참여 시간을 분 단위로 기록합니다. 관리자 접근은 staff 플래그와 권한이 필요합니다. 거래 입력 add_entry, 확정 confirm_entry, 발급 issue_receipt, 집계 view_entry를 역할에 맞게 지정하고 해당 목록의 view 권한을 부여합니다.

## 검증
`python manage.py test --noinput`은 격리 DB, 가상 메일, Chrome을 사용합니다. `python soak.py 3600`은 한 시간 동안 가상 거래·브라우저 크기를 바꿔 재검증합니다. 결과는 터미널에 JSON으로 출력합니다.

## 외부 연결 및 운영 전 미완료
- GitHub Pages 단독 접속 시 기존 메일 앱 방식이 유지됩니다. Django 홈페이지에서만 동일 출처 /contact와 가입 링크가 동작합니다. 운영 시 HTTPS 및 프록시, 도메인, 보안 쿠키, 고정 비밀키, 관리자 MFA, 중앙 요청 제한, 백업·복구 검증이 필요합니다.
- 실제 SMTP는 BMS_SMTP_HOST, BMS_SMTP_USER, BMS_SMTP_PASSWORD와 발신 계정 승인이 필요합니다. TLS 587을 사용합니다. 발송 재시도 및 배달 실패 수집은 미구현입니다.
- 약관, 개인정보보관, 가입 연령, 영수증 원본과 서명 및 세무 검토 필요. 실명 계정 전환, 기존 원장 이관, 환불·분할 기부, 결제사 연동, 정기후원, 본인확인 복구, 운영용 권한 분리 및 이사회 문서 기능은 후속 범위입니다.
- 실제 거래나 외부 메일로 자동 테스트하지 않습니다. Zelle 수취 계정과 입금 자료는 운영진 검증 대상입니다.
