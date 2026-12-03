"""Database models for users, repositories, jobs, tasks, evaluations, and settings."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.db.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), default="")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    repositories: Mapped[list["Repository"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class UserSettings(Base):
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(50), default="ollama")
    ai_model: Mapped[str] = mapped_column(String(120), default="qwen2.5-coder:3b")
    ollama_base_url: Mapped[str] = mapped_column(String(255), default="http://localhost:11434")
    hosted_base_url: Mapped[str] = mapped_column(String(255), default="")
    hosted_api_key_masked: Mapped[str] = mapped_column(String(255), default="")


class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    commit_hash: Mapped[str] = mapped_column(String(64), default="")
    preferred_ref: Mapped[str] = mapped_column(String(120), default="v4.5.4")
    status: Mapped[str] = mapped_column(String(50), default="registered")
    baseline_tests_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    workspace_path: Mapped[str] = mapped_column(String(600), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    owner: Mapped["User"] = relationship(back_populates="repositories")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_owner_status", "owner_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    repo_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"), index=True, nullable=False)
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), default="", index=True)
    status: Mapped[str] = mapped_column(String(32), default="queued")
    message: Mapped[str] = mapped_column(Text, default="")
    result_json: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TaskRecord(Base):
    __tablename__ = "task_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    repo_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"), index=True, nullable=False)
    task_id: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    generated_by: Mapped[str] = mapped_column(String(120), default="ollama:qwen2.5-coder:3b")
    baseline_failed: Mapped[bool] = mapped_column(Boolean, default=False)
    regression_passed: Mapped[bool] = mapped_column(Boolean, default=False)
    mutation_caught: Mapped[bool] = mapped_column(Boolean, default=False)
    solution_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    package_object_key: Mapped[str] = mapped_column(String(500), default="")
    instruction_md: Mapped[str] = mapped_column(Text, default="")


class EvaluationRecord(Base):
    __tablename__ = "evaluation_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    repo_id: Mapped[int] = mapped_column(ForeignKey("repositories.id"), index=True, nullable=False)
    task_id: Mapped[str] = mapped_column(String(32), nullable=False)
    nop_reward: Mapped[float | None] = mapped_column(Float, nullable=True)
    oracle_reward: Mapped[float | None] = mapped_column(Float, nullable=True)
    nop_duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    oracle_duration_sec: Mapped[float] = mapped_column(Float, default=0.0)
    valid: Mapped[bool] = mapped_column(Boolean, default=False)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
