#!/usr/bin/env bash
set -euo pipefail

BACKEND_URL="${AIDLC_URL_BACKEND:-http://127.0.0.1:8000}"
FRONTEND_URL="${AIDLC_URL_FRONTEND:-http://127.0.0.1:3000}"

echo "Checking backend health at ${BACKEND_URL}/health"
curl -fsS "${BACKEND_URL}/health" | grep -q '"status":"ok"'

echo "Checking frontend health at ${FRONTEND_URL}/api/health"
curl -fsS "${FRONTEND_URL}/api/health" | grep -q '"status":"ok"'

echo "Checking frontend pages render"
curl -fsS "${FRONTEND_URL}/login" | grep -q "CareerPilot AI"
curl -fsS "${FRONTEND_URL}/register" | grep -q "Create your account"
curl -fsS "${FRONTEND_URL}/jobs" | grep -q "Verified Job Discovery"

UNIQUE_EMAIL="smoke.$(date +%s)@example.com"
PASSWORD="SmokePassword123!"

echo "1. Registering candidate ${UNIQUE_EMAIL}"
REG_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"${UNIQUE_EMAIL}\",\"password\":\"${PASSWORD}\",\"confirm_password\":\"${PASSWORD}\",\"full_name\":\"Smoke Tester\"}")

ACCESS_TOKEN=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])' <<< "${REG_RESP}")
REFRESH_TOKEN=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["refresh_token"])' <<< "${REG_RESP}")

if [ -z "${ACCESS_TOKEN}" ] || [ -z "${REFRESH_TOKEN}" ]; then
  echo "Failed to obtain JWT tokens on registration"
  exit 1
fi

echo "2. Verifying candidate cannot access admin endpoints (expect 403)"
ADMIN_STATUS=$(curl -s -o /dev/null -w "%{http_code}" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  "${BACKEND_URL}/api/v1/admin/providers/ai")
if [ "${ADMIN_STATUS}" != "403" ]; then
  echo "Expected 403 for candidate accessing admin endpoint, got ${ADMIN_STATUS}"
  exit 1
fi

echo "3. Updating structured candidate profile"
PROFILE_RESP=$(curl -fsS -X PUT "${BACKEND_URL}/api/v1/profile" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "full_name": "Smoke Tester",
    "location": "New York, NY",
    "target_roles": ["Backend Engineer"],
    "technical_skills": ["Python", "FastAPI", "PostgreSQL"],
    "soft_skills": ["Communication"],
    "expected_salary_min": 120000,
    "expected_salary_max": 160000,
    "notice_period_days": 14,
    "workplace_preference": "hybrid"
  }')
echo "${PROFILE_RESP}" | grep -q '"workplace_preference":"hybrid"'

echo "4. Verifying Platform Administrator access"
ADMIN_EMAIL="${SEED_ADMIN_EMAIL:-admin@careerpilot.ai}"
ADMIN_PASSWORD="${SEED_ADMIN_PASSWORD:-AdminPass123!}"
ADMIN_LOGIN=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"${ADMIN_EMAIL}\",\"password\":\"${ADMIN_PASSWORD}\"}")
ADMIN_TOKEN=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])' <<< "${ADMIN_LOGIN}")

curl -fsS -H "Authorization: Bearer ${ADMIN_TOKEN}" "${BACKEND_URL}/api/v1/admin/providers/ai" | grep -q "openai"
curl -fsS -H "Authorization: Bearer ${ADMIN_TOKEN}" "${BACKEND_URL}/api/v1/admin/providers/jobs" | grep -q "adzuna"
curl -fsS -H "Authorization: Bearer ${ADMIN_TOKEN}" "${BACKEND_URL}/api/v1/admin/configs" | grep -q "auth.token_policy"
curl -fsS -H "Authorization: Bearer ${ADMIN_TOKEN}" "${BACKEND_URL}/api/v1/admin/audit-logs" | grep -q "user.register"

echo "4b. Verifying job discovery, deduplication, expiration, and admin ingestion"
JOBS_RESP=$(curl -fsS "${BACKEND_URL}/api/v1/jobs")
echo "${JOBS_RESP}" | grep -q "Senior Backend Engineer"
if echo "${JOBS_RESP}" | grep -q "Legacy Systems Analyst"; then
  echo "Expired job should not appear in active job search"
  exit 1
fi
curl -fsS "${BACKEND_URL}/api/v1/jobs?workplace_type=remote&salary_min=150000" | grep -q "Staff AI Platform Engineer"
curl -fsS -X POST "${BACKEND_URL}/api/v1/admin/jobs/ingest" \
  -H "Authorization: Bearer ${ADMIN_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{}' | grep -q '"runs"'
curl -fsS -H "Authorization: Bearer ${ADMIN_TOKEN}" "${BACKEND_URL}/api/v1/admin/jobs/ingestion-runs" | grep -q "completed"

echo "4c. Verifying explainable job compatibility scoring and skill gap breakdown"
MATCHES_RESP=$(curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/jobs/matches")
TOP_JOB_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["items"], "No matched jobs"; assert "overall_score" in d["items"][0]["compatibility"]; print(d["items"][0]["job"]["id"])' <<< "${MATCHES_RESP}")
COMPAT_RESP=$(curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/jobs/${TOP_JOB_ID}/compatibility")
python3 -c 'import json,sys; c=json.load(sys.stdin); assert len(c["factors"])==4; assert "matched_skills" in c and "partially_matched_skills" in c and "unmentioned_competencies" in c' <<< "${COMPAT_RESP}"

echo "4d. Verifying tailored resume generation, factual consistency check, diff, and PDF/DOCX download"
TAILOR_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/resumes/tailor" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"job_posting_id\":\"${TOP_JOB_ID}\",\"template_id\":\"modern_minimal\"}")
TAILORED_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["validation_report"]["passed"] is True; assert d["diff_summary"]["section_order_changes"]["reordered"] is True; print(d["id"])' <<< "${TAILOR_RESP}")
curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/resumes/tailored/${TAILORED_ID}/compare" | grep -q "summary_diff"
curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/resumes/tailored/${TAILORED_ID}/download?format=pdf" | head -c 4 | grep -q "%PDF"
DOCX_STATUS=$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/resumes/tailored/${TAILORED_ID}/download?format=docx")
if [ "${DOCX_STATUS}" != "200" ]; then
  echo "Expected 200 for DOCX download, got ${DOCX_STATUS}"
  exit 1
fi
curl -fsS "${FRONTEND_URL}/resumes" | grep -q "CareerPilot AI"

echo "4e. Verifying recruiter discovery, approval-gated Gmail outreach draft, and LinkedIn message generation"
DISCOVER_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/outreach/recruiters/discover" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"job_posting_id\":\"${TOP_JOB_ID}\"}")
RECRUITER_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); assert len(d)>=1; assert d[0]["is_verified"] is True; print(d[0]["id"])' <<< "${DISCOVER_RESP}")

curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/outreach/gmail/status" | grep -q '"connected":false'
curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/outreach/gmail/connect-url" | grep -q "gmail.send"

EMAIL_DRAFT_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/outreach/emails/draft" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"recruiter_id\":\"${RECRUITER_ID}\",\"job_posting_id\":\"${TOP_JOB_ID}\",\"tailored_resume_id\":\"${TAILORED_ID}\",\"attachment_format\":\"pdf\"}")
EMAIL_DRAFT_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="draft"; print(d["id"])' <<< "${EMAIL_DRAFT_RESP}")

APPROVE_NO_GMAIL_STATUS=$(curl -s -o /dev/null -w "%{http_code}" -X POST "${BACKEND_URL}/api/v1/outreach/emails/${EMAIL_DRAFT_ID}/approve" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"approved":true}')
if [ "${APPROVE_NO_GMAIL_STATUS}" != "400" ]; then
  echo "Expected 400 when approving email without Gmail OAuth connected, got ${APPROVE_NO_GMAIL_STATUS}"
  exit 1
fi

LINKEDIN_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/outreach/linkedin/generate" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"recruiter_id\":\"${RECRUITER_ID}\",\"job_posting_id\":\"${TOP_JOB_ID}\"}")
python3 -c 'import json,sys; d=json.load(sys.stdin); assert 0 < len(d["connection_note"]) <= 300; assert 0 < len(d["follow_up_message"]) <= 1500' <<< "${LINKEDIN_RESP}"

curl -fsS "${FRONTEND_URL}/outreach" | grep -q "CareerPilot AI"

echo "4f. Verifying Application Assistant (cover letter + form answers) and CRM lifecycle"
APP_CREATE_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/applications" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"job_posting_id\":\"${TOP_JOB_ID}\",\"tailored_resume_id\":\"${TAILORED_ID}\",\"status\":\"Saved\"}")
APP_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="Saved"; print(d["id"])' <<< "${APP_CREATE_RESP}")

curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/applications" | \
  python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["total"]>=1; assert len(d["statuses"])==13; assert "Ready to Apply" in d["statuses"]'

APP_PREP_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/applications/${APP_ID}/prepare" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}")
python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["review_status"]=="pending_review"; assert len(d["cover_letter_text"])>50; assert len(d["form_answers"])>=5' <<< "${APP_PREP_RESP}"

APP_APPROVE_PAYLOAD=$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({"cover_letter_text": d["cover_letter_text"], "form_answers": d["form_answers"], "approve_review": True}))' <<< "${APP_PREP_RESP}")
curl -fsS -X PUT "${BACKEND_URL}/api/v1/applications/${APP_ID}/assistant" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "${APP_APPROVE_PAYLOAD}" | grep -q '"review_status":"approved"'

curl -fsS -X PATCH "${BACKEND_URL}/api/v1/applications/${APP_ID}/status" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"status":"Applied","note":"Smoke test transition"}' | grep -q '"status":"Applied"'

curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/applications/${APP_ID}/activities" | grep -q "status_changed"
curl -fsS "${FRONTEND_URL}/applications" | grep -q "CareerPilot AI"

echo "4g. Verifying Event-Driven Automation, Notifications, and Threshold Preferences"
curl -fsS -X PUT "${BACKEND_URL}/api/v1/notifications/preferences" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"job_match_min_score":50,"deadline_reminder_hours":48,"interview_reminder_hours":24,"follow_up_business_days":5,"in_app_enabled":true,"email_enabled":true}' | grep -q '"job_match_min_score":50'

DEADLINE_ISO=$(python3 -c 'from datetime import datetime, timedelta, timezone; print((datetime.now(timezone.utc)+timedelta(hours=24)).isoformat())')
INTERVIEW_ISO=$(python3 -c 'from datetime import datetime, timedelta, timezone; print((datetime.now(timezone.utc)+timedelta(hours=12)).isoformat())')

curl -fsS -X PATCH "${BACKEND_URL}/api/v1/applications/${APP_ID}/status" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"status\":\"Interview Scheduled\",\"note\":\"Smoke test interview\",\"deadline_at\":\"${DEADLINE_ISO}\",\"interview_at\":\"${INTERVIEW_ISO}\"}" | grep -q '"status":"Interview Scheduled"'

EVAL_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/notifications/evaluate" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}")
python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["job_match_notifications"]>=1; assert d["deadline_notifications"]==1; assert d["interview_notifications"]==1' <<< "${EVAL_RESP}"

NOTIF_RESP=$(curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/notifications")
python3 -c 'import json,sys; d=json.load(sys.stdin); types={i["event_type"] for i in d["items"]}; assert {"job_match","application_deadline","interview_reminder"}.issubset(types); assert d["unread_count"]>=3' <<< "${NOTIF_RESP}"

curl -fsS -X POST "${BACKEND_URL}/api/v1/notifications/read-all" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" | grep -q '"marked_read"'
curl -fsS "${FRONTEND_URL}/notifications" | grep -q "CareerPilot AI"

echo "4h. Verifying AI Mock Interview Preparation and Performance Evaluation"
curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/interviews/domains" | grep -q "System Design"

INTERVIEW_START_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/interviews/sessions" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"domain\":\"Python\",\"job_posting_id\":\"${TOP_JOB_ID}\",\"input_mode\":\"text\",\"question_count\":3}")
INTERVIEW_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="in_progress"; assert len(d["questions"])==3; print(d["id"])' <<< "${INTERVIEW_START_RESP}")

INTERVIEW_SUBMIT_PAYLOAD=$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps({"responses":[{"question_id":q["id"],"answer_text":"In production we handle asyncio vs multiprocessing based on io-bound vs cpu-bound workloads, use Pydantic validation, and optimize memory with generators because latency and reliability matter.","input_mode":"text"} for q in d["questions"]]}))' <<< "${INTERVIEW_START_RESP}")
INTERVIEW_EVAL_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/interviews/sessions/${INTERVIEW_ID}/submit" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "${INTERVIEW_SUBMIT_PAYLOAD}")
python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="completed"; assert d["overall_score"] is not None; assert len(d["improvement_suggestions"])>=1' <<< "${INTERVIEW_EVAL_RESP}"

curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/interviews/sessions" | \
  python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["completed_count"]>=1; assert d["average_score"] is not None'
curl -fsS "${FRONTEND_URL}/interviews" | grep -q "CareerPilot AI"

echo "4i. Verifying Career Search Pipeline and Outreach Analytics Dashboard"
ANALYTICS_RESP=$(curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/analytics/dashboard")
python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["summary"]["total_applications"]>=1; assert d["summary"]["interview_count"]>=1; assert len(d["pipeline_funnel"])==6; assert len(d["source_efficacy"])>=1; assert len(d["recommendations"])>=1' <<< "${ANALYTICS_RESP}"
curl -fsS "${FRONTEND_URL}/analytics" | grep -q "CareerPilot AI"

echo "4j. Verifying Multi-Agent Orchestration, Approval Gate, and Audit/Cost Ledger"
ORCH_WF_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/orchestration/workflows" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"workflow_type\":\"full_application_prep\",\"job_posting_id\":\"${TOP_JOB_ID}\",\"prepare_approval_gate\":true,\"external_action_type\":\"application_submission\"}")
ORCH_WF_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="awaiting_approval"; assert len(d["steps"])==3; print(d["id"])' <<< "${ORCH_WF_RESP}")
ORCH_APPROVAL_ID=$(python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["output_payload"]["approval_request_id"])' <<< "${ORCH_WF_RESP}")

ORCH_CHALLENGE=$(curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/orchestration/approvals/${ORCH_APPROVAL_ID}/signature-challenge")
ORCH_SIG=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["signature"])' <<< "${ORCH_CHALLENGE}")

ORCH_DECIDE=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/orchestration/approvals/${ORCH_APPROVAL_ID}/decide" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"approved\":true,\"signature\":\"${ORCH_SIG}\",\"note\":\"Smoke test cryptographic approval\"}")
python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["status"]=="approved"; assert d["external_execution"]["status"]=="executed"' <<< "${ORCH_DECIDE}"

curl -fsS -H "Authorization: Bearer ${ACCESS_TOKEN}" "${BACKEND_URL}/api/v1/orchestration/workflows/${ORCH_WF_ID}" | grep -q '"status":"completed"'
curl -fsS -H "Authorization: Bearer ${ADMIN_TOKEN}" "${BACKEND_URL}/api/v1/admin/agent-executions" | \
  python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["total_executions"]>=4; assert d["total_tokens"]>0; assert d["total_cost_usd"]>0'
curl -fsS "${FRONTEND_URL}/orchestration" | grep -q "CareerPilot AI"

echo "5. Refreshing candidate token"
REFRESH_RESP=$(curl -fsS -X POST "${BACKEND_URL}/api/v1/auth/refresh" \
  -H "Content-Type: application/json" \
  -d "{\"refresh_token\":\"${REFRESH_TOKEN}\"}")
NEW_ACCESS=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])' <<< "${REFRESH_RESP}")
if [ -z "${NEW_ACCESS}" ]; then
  echo "Token refresh failed"
  exit 1
fi

echo "All CareerPilot AI smoke checks passed!"
