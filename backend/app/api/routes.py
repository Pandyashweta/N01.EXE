"""Authenticated FastAPI routes for N01 Web Platform."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.core.config import web_settings
from backend.app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    safe_join,
    validate_commit_ref,
    validate_github_url,
    verify_password,
)
from backend.app.db.models import EvaluationRecord, Job, Repository, TaskRecord, User, UserSettings
from backend.app.db.session import get_db
from backend.app.services.storage import storage_service
from backend.app.workers.tasks import enqueue_job

router = APIRouter(prefix="/api")


class RegisterReq(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    full_name: str = ""


class LoginReq(BaseModel):
    email: str
    password: str


class RepoCreateReq(BaseModel):
    url: str
    preferred_ref: str = "v4.5.4"


class SettingsUpdateReq(BaseModel):
    ai_provider: str = "ollama"
    ai_model: str = "qwen2.5-coder:3b"
    ollama_base_url: str = "http://localhost:11434"
    hosted_base_url: str = ""
    hosted_api_key: str = ""


class ChatReq(BaseModel):
    repo_id: int | None = None
    message: str = Field(min_length=1, max_length=4000)


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "n01-backend"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    redis_ok = True
    if web_settings.redis_url:
        try:
            import redis

            redis.from_url(web_settings.redis_url).ping()
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"Redis unavailable: {exc}") from exc
    return {"status": "ready", "db": True, "redis": redis_ok}


@router.post("/auth/register", status_code=201)
def register(req: RegisterReq, db: Session = Depends(get_db)) -> dict:
    email = req.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(email=email, full_name=req.full_name.strip(), password_hash=hash_password(req.password))
    db.add(user)
    db.flush()
    db.add(UserSettings(user_id=user.id))
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email)
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "email": user.email, "full_name": user.full_name}}


@router.post("/auth/login")
def login(req: LoginReq, db: Session = Depends(get_db)) -> dict:
    email = req.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(user.id, user.email)
    return {"access_token": token, "token_type": "bearer", "user": {"id": user.id, "email": user.email, "full_name": user.full_name}}


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)) -> dict:
    return {"id": user.id, "email": user.email, "full_name": user.full_name}


@router.delete("/auth/me")
def delete_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    user_ws = safe_join(web_settings.workspaces_root, f"user_{user.id}")
    if user_ws.exists():
        shutil.rmtree(user_ws, ignore_errors=True)
    user_store = safe_join(web_settings.storage_root, "users", str(user.id))
    if user_store.exists():
        shutil.rmtree(user_store, ignore_errors=True)
    db.query(EvaluationRecord).filter(EvaluationRecord.owner_id == user.id).delete()
    db.query(TaskRecord).filter(TaskRecord.owner_id == user.id).delete()
    db.query(Job).filter(Job.owner_id == user.id).delete()
    db.query(UserSettings).filter(UserSettings.user_id == user.id).delete()
    db.delete(user)
    db.commit()
    return {"status": "deleted"}


def _get_owned_repo(repo_id: int, user: User, db: Session) -> Repository:
    repo = db.get(Repository, repo_id)
    if not repo or repo.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Repository not found")
    return repo


def _enqueue_repo_job(
    repo: Repository,
    user: User,
    job_type: str,
    db: Session,
    idempotency_key: str = "",
) -> dict:
    if idempotency_key:
        existing_idem = (
            db.query(Job)
            .filter(
                Job.owner_id == user.id,
                Job.repo_id == repo.id,
                Job.idempotency_key == idempotency_key,
            )
            .first()
        )
        if existing_idem:
            return {"job_id": existing_idem.id, "status": existing_idem.status, "job_type": existing_idem.job_type, "deduplicated": True}

    existing_active = (
        db.query(Job)
        .filter(
            Job.owner_id == user.id,
            Job.repo_id == repo.id,
            Job.job_type == job_type,
            Job.status.in_(["queued", "running"]),
        )
        .first()
    )
    if existing_active:
        return {"job_id": existing_active.id, "status": existing_active.status, "job_type": existing_active.job_type, "deduplicated": True}

    job = Job(
        owner_id=user.id,
        repo_id=repo.id,
        job_type=job_type,
        idempotency_key=idempotency_key,
        status="queued",
        message=f"Queued {job_type} (waiting for worker slot...)",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    enqueue_job(job.id)
    return {"job_id": job.id, "status": job.status, "job_type": job.job_type, "deduplicated": False}


@router.get("/repositories")
def list_repositories(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    repos = (
        db.query(Repository)
        .filter(Repository.owner_id == user.id)
        .order_by(Repository.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "url": r.url,
            "commit_hash": r.commit_hash,
            "preferred_ref": r.preferred_ref,
            "status": r.status,
            "baseline_tests_ok": r.baseline_tests_ok,
        }
        for r in repos
    ]


@router.post("/repositories", status_code=201)
def create_repository(
    req: RepoCreateReq,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    norm_url, repo_name = validate_github_url(req.url)
    ref = validate_commit_ref(req.preferred_ref) or "HEAD"

    existing = (
        db.query(Repository)
        .filter(Repository.owner_id == user.id, Repository.url == norm_url, Repository.preferred_ref == ref)
        .first()
    )
    if existing:
        return {
            "id": existing.id,
            "name": existing.name,
            "url": existing.url,
            "preferred_ref": existing.preferred_ref,
            "status": existing.status,
        }

    repo = Repository(
        owner_id=user.id,
        name=repo_name,
        url=norm_url,
        preferred_ref=ref,
        status="registered",
    )
    db.add(repo)
    db.flush()
    ws = safe_join(web_settings.workspaces_root, f"user_{user.id}", f"repo_{repo.id}")
    ws.mkdir(parents=True, exist_ok=True)
    repo.workspace_path = str(ws)
    db.commit()
    db.refresh(repo)
    return {"id": repo.id, "name": repo.name, "url": repo.url, "preferred_ref": repo.preferred_ref, "status": repo.status}


def _bg_rmtree(path_str: str) -> None:
    import os, stat, threading
    def _on_err(func, p, _exc):
        try:
            os.chmod(p, stat.S_IWRITE)
            func(p)
        except Exception:
            pass
    def _run():
        p = Path(path_str)
        if p.exists():
            shutil.rmtree(p, onerror=_on_err)
    threading.Thread(target=_run, daemon=True).start()


@router.delete("/repositories")
def clear_repositories(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    repos = db.query(Repository).filter(Repository.owner_id == user.id).all()
    ws_paths = [r.workspace_path for r in repos if r.workspace_path]
    db.query(EvaluationRecord).filter(EvaluationRecord.owner_id == user.id).delete()
    db.query(TaskRecord).filter(TaskRecord.owner_id == user.id).delete()
    db.query(Job).filter(Job.owner_id == user.id).delete()
    db.query(Repository).filter(Repository.owner_id == user.id).delete()
    db.commit()
    for wp in ws_paths:
        _bg_rmtree(wp)
    return {"status": "cleared"}


@router.delete("/repositories/{repo_id}")
def delete_repository(repo_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    repo = _get_owned_repo(repo_id, user, db)
    ws_path = repo.workspace_path
    db.query(EvaluationRecord).filter(EvaluationRecord.repo_id == repo.id, EvaluationRecord.owner_id == user.id).delete()
    db.query(TaskRecord).filter(TaskRecord.repo_id == repo.id, TaskRecord.owner_id == user.id).delete()
    db.query(Job).filter(Job.repo_id == repo.id, Job.owner_id == user.id).delete()
    db.delete(repo)
    db.commit()
    if ws_path:
        _bg_rmtree(ws_path)
    return {"status": "deleted", "repo_id": repo_id}


@router.post("/repositories/{repo_id}/{action}")
def trigger_action(
    repo_id: int,
    action: str,
    idempotency_key: str = Header(default="", alias="Idempotency-Key"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if action not in {"clone", "analyze", "discover", "generate", "validate", "cleanup", "run_all"}:
        raise HTTPException(status_code=400, detail="Unsupported action")
    repo = _get_owned_repo(repo_id, user, db)
    return _enqueue_repo_job(repo, user, action, db, idempotency_key=idempotency_key.strip()[:128])


@router.get("/repositories/{repo_id}/analysis")
def get_analysis(repo_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    repo = _get_owned_repo(repo_id, user, db)
    p = Path(repo.workspace_path) / "analysis" / "repository_analysis.json"
    if not p.exists():
        return {"available": False}
    return {"available": True, "data": json.loads(p.read_text(encoding="utf-8"))}


@router.get("/repositories/{repo_id}/discovery")
def get_discovery(repo_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    repo = _get_owned_repo(repo_id, user, db)
    p = Path(repo.workspace_path) / "analysis" / "feature_opportunities.json"
    if not p.exists():
        return {"available": False, "items": []}
    return {"available": True, "items": json.loads(p.read_text(encoding="utf-8"))}


@router.get("/repositories/{repo_id}/tasks")
def get_tasks(
    repo_id: int,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    repo = _get_owned_repo(repo_id, user, db)
    rows = (
        db.query(TaskRecord)
        .filter(TaskRecord.repo_id == repo.id, TaskRecord.owner_id == user.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": t.id,
            "task_id": t.task_id,
            "title": t.title,
            "category": t.category,
            "generated_by": t.generated_by,
            "baseline_failed": t.baseline_failed,
            "regression_passed": t.regression_passed,
            "mutation_caught": t.mutation_caught,
            "solution_verified": t.solution_verified,
            "instruction_md": t.instruction_md,
        }
        for t in rows
    ]


@router.get("/repositories/{repo_id}/evaluations")
def get_evaluations(
    repo_id: int,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    repo = _get_owned_repo(repo_id, user, db)
    rows = (
        db.query(EvaluationRecord)
        .filter(EvaluationRecord.repo_id == repo.id, EvaluationRecord.owner_id == user.id)
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": e.id,
            "task_id": e.task_id,
            "nop_reward": e.nop_reward,
            "oracle_reward": e.oracle_reward,
            "nop_duration_sec": e.nop_duration_sec,
            "oracle_duration_sec": e.oracle_duration_sec,
            "valid": e.valid,
        }
        for e in rows
    ]


@router.get("/repositories/{repo_id}/reports")
def get_reports(repo_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    repo = _get_owned_repo(repo_id, user, db)
    p = Path(repo.workspace_path) / "reports" / "pipeline_report.json"
    if not p.exists():
        return {"available": False}
    return {"available": True, "report": json.loads(p.read_text(encoding="utf-8"))}


@router.get("/jobs")
def list_jobs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    jobs = (
        db.query(Job)
        .filter(Job.owner_id == user.id)
        .order_by(Job.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [
        {
            "id": j.id,
            "repo_id": j.repo_id,
            "job_type": j.job_type,
            "status": j.status,
            "message": j.message,
            "created_at": j.created_at.isoformat() if j.created_at else "",
        }
        for j in jobs
    ]


@router.get("/downloads/tasks/{task_record_id}")
def download_task_zip(
    task_record_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    rec = db.get(TaskRecord, task_record_id)
    if not rec or rec.owner_id != user.id:
        raise HTTPException(status_code=404, detail="Task package not found")
    path = storage_service.get_local_path(rec.package_object_key)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Package archive missing")
    return FileResponse(path=str(path), filename=f"{rec.task_id}.zip", media_type="application/zip")


@router.get("/settings")
def get_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    cfg = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    if not cfg:
        cfg = UserSettings(user_id=user.id)
        db.add(cfg)
        db.commit()
        db.refresh(cfg)
    return {
        "ai_provider": cfg.ai_provider,
        "ai_model": cfg.ai_model,
        "ollama_base_url": cfg.ollama_base_url,
        "hosted_base_url": cfg.hosted_base_url,
        "has_hosted_key": bool(cfg.hosted_api_key_masked),
        "max_repos_per_user": web_settings.max_repos_per_user,
        "max_concurrent_jobs_per_user": web_settings.max_concurrent_jobs_per_user,
    }


@router.put("/settings")
def update_settings(
    req: SettingsUpdateReq,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if req.ai_provider not in {"ollama", "hosted"}:
        raise HTTPException(status_code=400, detail="Unsupported AI provider")
    cfg = db.query(UserSettings).filter(UserSettings.user_id == user.id).first()
    if not cfg:
        cfg = UserSettings(user_id=user.id)
        db.add(cfg)
    cfg.ai_provider = req.ai_provider
    cfg.ai_model = req.ai_model
    cfg.ollama_base_url = req.ollama_base_url
    cfg.hosted_base_url = req.hosted_base_url
    if req.hosted_api_key:
        cfg.hosted_api_key_masked = req.hosted_api_key
    db.commit()
    return {"status": "updated"}


@router.post("/chat")
def chat_with_workspace(
    req: ChatReq,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    from n01.config import load_settings
    from n01.llm.ollama_client import OllamaClient, OllamaError

    context_parts: list[str] = []
    if req.repo_id is not None:
        repo = _get_owned_repo(req.repo_id, user, db)
        context_parts.append(f"Repository: {repo.name} ({repo.url}) | Status: {repo.status} | Commit: {repo.commit_hash or repo.preferred_ref}")
        ws = Path(repo.workspace_path)
        for label, rel in [
            ("Analysis", ws / "analysis" / "repository_analysis.json"),
            ("Discovery", ws / "analysis" / "feature_opportunities.json"),
            ("Report", ws / "reports" / "pipeline_report.json"),
        ]:
            if rel.exists():
                context_parts.append(f"{label}: {rel.read_text(encoding='utf-8')[:1200]}")

    llm_cfg = load_settings().llm.model_copy(update={"max_tokens": 220, "num_ctx": 2048, "timeout_sec": 35, "max_retries": 0})
    llm = OllamaClient(llm_cfg)
    if llm.is_running() and llm.is_model_available() and not llm._lock.locked():
        try:
            prompt = (
                "Repository Context:\n"
                + ("\n\n".join(context_parts) if context_parts else "No repository selected yet.")
                + f"\n\nUser Question: {req.message}\n\n"
                "Provide a detailed, structured engineering response with bullet points, "
                "specific file/module names, architectural insights, and actionable details based on the context."
            )
            reply = llm.generate(
                prompt=prompt,
                system=(
                    "You are N01, a senior AI software architect and engineering assistant. "
                    "Always give detailed, structured, multi-paragraph or bulleted technical answers."
                ),
            )
            return {"reply": reply, "model": llm.config.model}
        except OllamaError:
            pass

    fallback = (
        "Detailed Workspace Summary (Ollama is busy or offline):\n"
        + ("\n".join(f"- {p}" for p in context_parts) if context_parts else "- No repository selected yet. Add a GitHub repository in REPO_BOX.EXE and click ADD & RUN.")
    )
    return {"reply": fallback, "model": "deterministic-fallback"}
