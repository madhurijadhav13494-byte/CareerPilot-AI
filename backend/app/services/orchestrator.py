import concurrent.futures
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, TypeVar

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.application import JobApplication
from app.models.job import JobPosting
from app.models.orchestration import WorkflowExecution
from app.models.profile import CandidateProfile
from app.models.tailored_resume import TailoredResume
from app.models.user import User
from app.schemas.orchestration import (
    ApplicationPrepAgentOutput,
    JobMatchingAgentOutput,
    ResumeTailoringAgentOutput,
    WorkflowTriggerRequest,
)
from app.services.application_assistant import generate_cover_letter_and_answers
from app.services.approval_gate import create_approval_request
from app.services.audit import record_agent_execution, record_audit_log
from app.services.job_matching import evaluate_job_compatibility
from app.services.resume_tailor import tailor_resume_for_job

TOutput = TypeVar("TOutput", bound=BaseModel)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def run_step_with_policy(
    db: Session,
    *,
    workflow: WorkflowExecution,
    step_name: str,
    agent_name: str,
    action_type: str,
    resource_type: str,
    output_schema: type[TOutput],
    fn: Callable[[], tuple[dict[str, Any], uuid.UUID | None, int, int]],
    timeout_seconds: int,
    max_retries: int,
) -> tuple[TOutput, dict[str, Any]]:
    """Execute a sub-agent step with timeout, retries, Pydantic validation, and audit."""
    step_started = _utc_now()
    last_error: str | None = None
    attempts = 0
    total_latency_ms = 0

    for attempt in range(1, max_retries + 2):
        attempts = attempt
        t0 = time.monotonic()
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(fn)
                raw_output, resource_id, prompt_toks, completion_toks = future.result(
                    timeout=timeout_seconds
                )
            elapsed_ms = max(1, int((time.monotonic() - t0) * 1000))
            total_latency_ms += elapsed_ms

            validated = output_schema.model_validate(raw_output)
            record_agent_execution(
                db,
                user_id=workflow.user_id,
                workflow_execution_id=workflow.id,
                agent_name=agent_name,
                action_type=action_type,
                resource_type=resource_type,
                resource_id=resource_id,
                status="completed",
                attempt_number=attempt,
                prompt_tokens=prompt_toks,
                completion_tokens=completion_toks,
                latency_ms=elapsed_ms,
            )
            step_record = {
                "step_name": step_name,
                "agent_name": agent_name,
                "status": "completed",
                "attempts": attempts,
                "timeout_seconds": timeout_seconds,
                "latency_ms": total_latency_ms,
                "schema_validated": True,
                "output_summary": validated.model_dump(mode="json"),
                "error": None,
                "started_at": step_started.isoformat(),
                "completed_at": _utc_now().isoformat(),
            }
            return validated, step_record

        except (concurrent.futures.TimeoutError, TimeoutError) as exc:
            elapsed_ms = max(1, int((time.monotonic() - t0) * 1000))
            total_latency_ms += elapsed_ms
            last_error = f"Step '{step_name}' timed out after {timeout_seconds}s: {exc}"
        except ValidationError as exc:
            elapsed_ms = max(1, int((time.monotonic() - t0) * 1000))
            total_latency_ms += elapsed_ms
            last_error = f"Schema validation failed for '{step_name}': {exc}"
        except Exception as exc:
            elapsed_ms = max(1, int((time.monotonic() - t0) * 1000))
            total_latency_ms += elapsed_ms
            last_error = str(exc)

        is_final = attempt >= (max_retries + 1)
        record_agent_execution(
            db,
            user_id=workflow.user_id,
            workflow_execution_id=workflow.id,
            agent_name=agent_name,
            action_type=action_type,
            resource_type=resource_type,
            resource_id=workflow.id,
            status="failed" if is_final else "retried",
            attempt_number=attempt,
            prompt_tokens=40,
            completion_tokens=0,
            latency_ms=elapsed_ms,
            error_message=last_error,
        )
        if not is_final:
            workflow.retry_count += 1

    raise RuntimeError(last_error or f"Step '{step_name}' failed")


def execute_career_workflow(
    db: Session,
    *,
    user: User,
    profile: CandidateProfile | None,
    req: WorkflowTriggerRequest,
) -> WorkflowExecution:
    """Coordinate multi-agent workflows with schema validation, retries, and approval gates."""
    job: JobPosting | None = None
    if req.job_posting_id:
        job = (
            db.query(JobPosting)
            .filter(JobPosting.id == req.job_posting_id, JobPosting.is_active.is_(True))
            .first()
        )
    if not job:
        job = (
            db.query(JobPosting)
            .filter(JobPosting.is_active.is_(True))
            .order_by(JobPosting.created_at.desc())
            .first()
        )
    if not job:
        raise ValueError("No active job posting available for workflow orchestration")

    if not profile:
        profile = CandidateProfile(user_id=user.id, full_name=user.full_name)
        db.add(profile)
        db.flush()

    workflow = WorkflowExecution(
        user_id=user.id,
        workflow_type=req.workflow_type,
        status="running",
        current_step="job_matching",
        steps=[],
        input_payload=req.model_dump(mode="json"),
        timeout_seconds=req.timeout_seconds,
        max_retries=req.max_retries,
        retry_count=0,
    )
    db.add(workflow)
    db.flush()

    record_audit_log(
        db,
        user_id=user.id,
        action="orchestrator.workflow.started",
        resource_type="workflow_execution",
        resource_id=workflow.id,
        details={"workflow_type": req.workflow_type, "job_posting_id": str(job.id)},
    )

    steps_log: list[dict[str, Any]] = []
    output_payload: dict[str, Any] = {"job_posting_id": str(job.id)}

    try:
        # Step 1: Job Matching Sub-Agent
        workflow.current_step = "job_matching"

        def _run_matching() -> tuple[dict[str, Any], uuid.UUID | None, int, int]:
            compat = evaluate_job_compatibility(profile, job)
            payload = {
                "job_id": job.id,
                "job_title": job.job_title,
                "company_name": job.company,
                "overall_score": compat.overall_score,
                "matched_skills": compat.matched_skills,
                "partially_matched_skills": compat.partially_matched_skills,
                "missing_skills": compat.unmentioned_competencies,
            }
            return payload, job.id, 180, 95

        match_out, match_step = run_step_with_policy(
            db,
            workflow=workflow,
            step_name="job_matching",
            agent_name="job_matching_agent",
            action_type="evaluate_compatibility",
            resource_type="job_posting",
            output_schema=JobMatchingAgentOutput,
            fn=_run_matching,
            timeout_seconds=req.timeout_seconds,
            max_retries=req.max_retries,
        )
        steps_log.append(match_step)
        output_payload["compatibility"] = match_out.model_dump(mode="json")

        # Step 2: Resume Tailoring Sub-Agent
        workflow.current_step = "resume_tailoring"

        def _run_tailoring() -> tuple[dict[str, Any], uuid.UUID | None, int, int]:
            tailored_content, diff_summary, validation_report, baseline_snapshot = (
                tailor_resume_for_job(profile, user, job, req.template_id)
            )
            tailored = TailoredResume(
                user_id=user.id,
                job_posting_id=job.id,
                template_id=req.template_id,
                baseline_snapshot=baseline_snapshot,
                tailored_content=tailored_content,
                diff_summary=diff_summary,
                validation_report=validation_report,
            )
            db.add(tailored)
            db.flush()
            payload = {
                "tailored_resume_id": tailored.id,
                "template_id": tailored.template_id,
                "validation_passed": bool(validation_report.get("passed", False)),
                "matched_keywords": list(diff_summary.get("matched_keywords", [])),
            }
            return payload, tailored.id, 320, 210

        tailor_out, tailor_step = run_step_with_policy(
            db,
            workflow=workflow,
            step_name="resume_tailoring",
            agent_name="resume_tailoring_agent",
            action_type="tailor_resume",
            resource_type="tailored_resume",
            output_schema=ResumeTailoringAgentOutput,
            fn=_run_tailoring,
            timeout_seconds=req.timeout_seconds,
            max_retries=req.max_retries,
        )
        steps_log.append(tailor_step)
        output_payload["tailored_resume"] = tailor_out.model_dump(mode="json")

        # Step 3 (Optional/Full Prep): Application Prep & Mandatory Approval Gate
        if (
            req.workflow_type in {"full_application_prep", "outreach_workflow"}
            or req.prepare_approval_gate
        ):
            workflow.current_step = "application_prep"

            def _run_app_prep() -> tuple[dict[str, Any], uuid.UUID | None, int, int]:
                cover_letter, form_answers = generate_cover_letter_and_answers(
                    user=user,
                    profile=profile,
                    job=job,
                )
                app_row = db.scalar(
                    select(JobApplication).where(
                        JobApplication.user_id == user.id,
                        JobApplication.job_posting_id == job.id,
                    )
                )
                if app_row is None:
                    app_row = JobApplication(
                        user_id=user.id,
                        job_posting_id=job.id,
                        tailored_resume_id=tailor_out.tailored_resume_id,
                        status="Ready to Apply",
                        review_status="pending_review",
                        cover_letter_text=cover_letter,
                        form_answers=form_answers,
                    )
                    db.add(app_row)
                else:
                    app_row.tailored_resume_id = tailor_out.tailored_resume_id
                    app_row.cover_letter_text = cover_letter
                    app_row.form_answers = form_answers
                db.flush()
                payload = {
                    "application_id": app_row.id,
                    "cover_letter_length": len(cover_letter),
                    "form_answers_count": len(form_answers),
                    "needs_approval": True,
                }
                return payload, app_row.id, 260, 180

            prep_out, prep_step = run_step_with_policy(
                db,
                workflow=workflow,
                step_name="application_prep",
                agent_name="application_prep_agent",
                action_type="prepare_external_payload",
                resource_type="job_application",
                output_schema=ApplicationPrepAgentOutput,
                fn=_run_app_prep,
                timeout_seconds=req.timeout_seconds,
                max_retries=req.max_retries,
            )
            steps_log.append(prep_step)
            output_payload["application_prep"] = prep_out.model_dump(mode="json")

            if req.prepare_approval_gate:
                approval = create_approval_request(
                    db,
                    user_id=user.id,
                    action_type=req.external_action_type,
                    resource_type="job_application",
                    resource_id=prep_out.application_id,
                    workflow_execution_id=workflow.id,
                    payload={
                        "job_id": str(job.id),
                        "job_title": job.job_title,
                        "company_name": job.company,
                        "application_id": str(prep_out.application_id),
                        "tailored_resume_id": str(tailor_out.tailored_resume_id),
                    },
                )
                output_payload["approval_request_id"] = str(approval.id)
                workflow.steps = steps_log
                workflow.output_payload = output_payload
                workflow.status = "awaiting_approval"
                workflow.current_step = "approval_gate"
                return workflow

        workflow.steps = steps_log
        workflow.output_payload = output_payload
        workflow.status = "completed"
        workflow.current_step = "completed"
        workflow.completed_at = _utc_now()
        return workflow

    except Exception as exc:
        workflow.steps = steps_log
        workflow.output_payload = output_payload
        workflow.status = "failed"
        workflow.error_message = str(exc)
        workflow.completed_at = _utc_now()
        record_audit_log(
            db,
            user_id=user.id,
            action="orchestrator.workflow.failed",
            resource_type="workflow_execution",
            resource_id=workflow.id,
            details={"error": str(exc), "retry_count": workflow.retry_count},
        )
        return workflow
