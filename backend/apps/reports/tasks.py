"""Celery tasks for async report generation."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from celery import shared_task
from sqlalchemy import select

from core.celery_app import celery_app
from core.database import async_session
from apps.reports.service import ReportService
from apps.reports.schemas import (
    ReportConfig,
    MatchReportConfig,
    YearlyPredictionConfig,
    WhiteLabelConfig,
)
from apps.reports.models import ReportJob, ReportJobStatus, ReportType
from apps.notifications.service import NotificationService
from apps.notifications.models import NotificationType
from apps.notifications.schemas import NotificationCreate


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_birth_chart_report(self, job_id: str) -> dict[str, Any]:
    """Generate birth chart report asynchronously."""
    return _generate_report_sync(
        job_id=job_id,
        report_type=ReportType.BIRTH_CHART,
        generate_func=lambda svc, config: svc.generate(config),
    )


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_match_report(self, job_id: str) -> dict[str, Any]:
    """Generate kundali matching report asynchronously."""
    return _generate_report_sync(
        job_id=job_id,
        report_type=ReportType.KUNDALI_MATCH,
        generate_func=lambda svc, config: svc.generate_match(config),
    )


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def generate_yearly_report(self, job_id: str) -> dict[str, Any]:
    """Generate yearly prediction report asynchronously."""
    return _generate_report_sync(
        job_id=job_id,
        report_type=ReportType.YEARLY_PREDICTION,
        generate_func=lambda svc, config: svc.generate_yearly(config),
    )


def _generate_report_sync(
    job_id: str,
    report_type: ReportType,
    generate_func,
) -> dict[str, Any]:
    """Synchronous report generation logic (run in Celery worker)."""
    import asyncio

    async def _run():
        async with async_session() as session:
            # Get job
            result = await session.execute(
                select(ReportJob).where(ReportJob.id == uuid.UUID(job_id))
            )
            job = result.scalar_one_or_none()
            if not job:
                return {"success": False, "error": "Job not found"}

            # Update status to processing
            job.status = ReportJobStatus.PROCESSING
            job.started_at = datetime.now(timezone.utc)
            await session.flush()

            try:
                # Build config from job data
                config = _build_config(job, report_type)

                # Generate report
                svc = ReportService()
                pdf_bytes = generate_func(svc, config)

                # Save PDF to file
                filename = _save_report_file(job_id, report_type, pdf_bytes)

                # Update job with success
                job.status = ReportJobStatus.COMPLETED
                job.completed_at = datetime.now(timezone.utc)
                job.file_path = filename
                job.file_size = len(pdf_bytes)
                job.page_count = _estimate_pages(pdf_bytes)

                # Send notification
                await _notify_user(session, job, success=True)

                await session.commit()
                return {
                    "success": True,
                    "file_path": filename,
                    "file_size": len(pdf_bytes),
                }

            except Exception as e:
                # Update job with failure
                job.status = ReportJobStatus.FAILED
                job.completed_at = datetime.now(timezone.utc)
                job.error_message = str(e)

                # Send failure notification
                await _notify_user(session, job, success=False, error=str(e))

                await session.commit()
                raise

    return asyncio.run(_run())


def _build_config(job: ReportJob, report_type: ReportType):
    """Build report config from job data."""
    wl_data = job.white_label_config or {}
    white_label = WhiteLabelConfig(**wl_data) if wl_data else None

    base_config = {
        "white_label": white_label,
        "language": job.language or "en",
    }

    if report_type == ReportType.BIRTH_CHART:
        return ReportConfig(
            chart_data=job.chart_data,
            include_dasha=job.include_dasha,
            include_yogas=job.include_yogas,
            include_transits=job.include_transits,
            include_aspects=job.include_aspects,
            **base_config,
        )
    elif report_type == ReportType.KUNDALI_MATCH:
        return MatchReportConfig(
            chart_1_data=job.chart_data.get("chart_1", {}),
            chart_2_data=job.chart_data.get("chart_2", {}),
            match_result=job.chart_data.get("match_result", {}),
            include_manglik=job.include_manglik,
            include_detailed_breakdown=job.include_detailed_breakdown,
            **base_config,
        )
    elif report_type == ReportType.YEARLY_PREDICTION:
        return YearlyPredictionConfig(
            chart_data=job.chart_data,
            year=job.year or 2024,
            include_transits=job.include_transits,
            include_dasha=job.include_dasha,
            include_monthly=job.include_monthly,
            include_remedies=job.include_remedies,
            **base_config,
        )
    else:
        raise ValueError(f"Unknown report type: {report_type}")


def _save_report_file(job_id: str, report_type: ReportType, pdf_bytes: bytes) -> str:
    """Save PDF to filesystem and return path."""
    # Create directory
    base_dir = Path("/tmp/luck_reports")
    base_dir.mkdir(parents=True, exist_ok=True)

    # Generate filename
    type_prefix = {
        ReportType.BIRTH_CHART: "chart",
        ReportType.KUNDALI_MATCH: "match",
        ReportType.YEARLY_PREDICTION: "yearly",
    }[report_type]

    filename = f"{type_prefix}_{job_id}.pdf"
    filepath = base_dir / filename

    with open(filepath, "wb") as f:
        f.write(pdf_bytes)

    return str(filepath)


def _estimate_pages(pdf_bytes: bytes) -> int:
    """Estimate page count from PDF bytes."""
    # Simple heuristic: ~3KB per page for text-heavy PDFs
    return max(1, len(pdf_bytes) // 3000)


async def _notify_user(
    session,
    job: ReportJob,
    success: bool,
    error: str | None = None,
):
    """Send in-app notification about report completion."""
    notif_service = NotificationService(session)

    if success:
        title = "Report Ready"
        message = f"Your {job.report_type.value.replace('_', ' ').title()} report has been generated and is ready for download."
    else:
        title = "Report Generation Failed"
        message = f"Your {job.report_type.value.replace('_', ' ').title()} report could not be generated: {error}"

    await notif_service.create(NotificationCreate(
        user_id=job.user_id,
        type=NotificationType.REPORT_READY if success else NotificationType.REPORT_FAILED,
        title=title,
        message=message,
        link=f"/reports/{job.id}/download" if success else None,
    ))


@shared_task
def cleanup_old_reports() -> dict[str, int]:
    """Clean up old report files and job records."""
    import asyncio

    async def _run():
        from datetime import timedelta
        from sqlalchemy import delete

        async with async_session_maker() as session:
            # Delete job records older than 30 days
            cutoff = datetime.now(timezone.utc) - timedelta(days=30)

            # Get old jobs to clean up files
            result = await session.execute(
                select(ReportJob).where(
                    ReportJob.created_at < cutoff,
                    ReportJob.status.in_([ReportJobStatus.COMPLETED, ReportJobStatus.FAILED]),
                )
            )
            old_jobs = list(result.scalars().all())

            # Delete files
            deleted_files = 0
            for job in old_jobs:
                if job.file_path:
                    try:
                        Path(job.file_path).unlink(missing_ok=True)
                        deleted_files += 1
                    except Exception:
                        pass

            # Delete job records
            await session.execute(
                delete(ReportJob).where(
                    ReportJob.created_at < cutoff,
                    ReportJob.status.in_([ReportJobStatus.COMPLETED, ReportJobStatus.FAILED]),
                )
            )
            await session.commit()

            return {"deleted_jobs": len(old_jobs), "deleted_files": deleted_files}

    return asyncio.run(_run())