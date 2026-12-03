"""Command-line interface for N01."""

from __future__ import annotations

import argparse
import json
import sys

from n01.config import load_settings
from n01.env_check import check_environment
from n01.main import N01Pipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="n01", description="N01 — Zero-Cost AI Coding Task Factory")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Initialize workspace and verify environment")
    sub.add_parser("check", help="Check Python, Git, Docker, Harbor, Node.js, pnpm, and Ollama")

    repo_p = sub.add_parser("repository", help="Repository operations")
    repo_sub = repo_p.add_subparsers(dest="repo_cmd", required=True)
    clone_p = repo_sub.add_parser("clone", help="Clone target repository and verify baseline")
    clone_p.add_argument("--skip-install", action="store_true", help="Skip pnpm install if already installed")
    repo_sub.add_parser("analyze", help="Analyze target repository and produce repository_analysis.json")

    gen_p = sub.add_parser("generate", help="Generate feature tasks, tests, and reference solutions")
    gen_p.add_argument("--count", type=int, default=5, help="Number of tasks to generate")

    sub.add_parser("package", help="Build Harbor-compatible task packages")

    val_p = sub.add_parser("validate", help="Execute Harbor NOP and Oracle checks")
    val_p.add_argument("--task", action="append", help="Specific task-XX to validate")

    sub.add_parser("report", help="Generate final evaluation report")
    run_p = sub.add_parser("run", help="Execute the complete pipeline")
    run_p.add_argument("--count", type=int, default=5, help="Number of tasks to generate")
    run_p.add_argument("--skip-install", action="store_true", help="Skip pnpm install")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    settings = load_settings()
    pipeline = N01Pipeline(settings)

    if args.command in ("init", "check"):
        if args.command == "init":
            for d in (settings.analysis_dir, settings.generated_dir, settings.reports_dir):
                d.mkdir(parents=True, exist_ok=True)
        report = check_environment(settings)
        print(report.model_dump_json(indent=2))
        return 0 if report.ready else 1

    if args.command == "repository":
        if args.repo_cmd == "clone":
            baseline = pipeline.repo_manager.verify_baseline(skip_install=args.skip_install)
            print(baseline.model_dump_json(indent=2))
            return 0 if baseline.tests_ok else 1
        if args.repo_cmd == "analyze":
            baseline = pipeline.load_baseline()
            analysis = pipeline.analyzer.analyze(baseline.commit_hash)
            print(analysis.model_dump_json(indent=2))
            return 0

    if args.command in ("generate", "package"):
        dirs = pipeline.generate_and_package(count=args.count if args.command == "generate" else settings.generation.target_task_count)
        print(json.dumps({"packaged": [str(d) for d in dirs]}, indent=2))
        return 0

    if args.command == "validate":
        results = pipeline.validate_packages(task_ids=args.task)
        print(json.dumps([r.model_dump() for r in results], indent=2))
        return 0 if all(r.valid for r in results) else 1

    if args.command == "report":
        report = pipeline.build_report()
        print(report.model_dump_json(indent=2))
        return 0

    if args.command == "run":
        pipeline.repo_manager.verify_baseline(skip_install=args.skip_install)
        pipeline.generate_and_package(count=args.count)
        results = pipeline.validate_packages()
        report = pipeline.build_report()
        print(report.model_dump_json(indent=2))
        return 0 if all(r.valid for r in results) else 1

    return 1


if __name__ == "__main__":
    sys.exit(main())
