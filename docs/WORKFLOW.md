# N01 — System Workflow Documentation

**Project:** N01 — Autonomous Engineering Intelligence  
**Hackathon:** Innodata AI Hackathon 2026  
**Track:** Track 1 — Coding Task Factory  
**Version:** 1.0

## 1. Purpose

N01 is an automated AI-powered software engineering task generation and evaluation pipeline.

Its primary objective is to transform an existing open-source software repository into five distinct, realistic, independently testable feature-development tasks.

The system combines repository analysis, feature discovery, local AI inference, automated test generation, reference implementation, Harbor packaging, and Docker-based evaluation.

## 2. Input

N01 accepts an approved GitHub repository as its primary input.

Initial repository:
- Repository: colinhacks/zod
- Language: TypeScript
- Package manager: pnpm
- Test framework: Vitest

The repository must be checked out at a real, stable commit.

The complete 40-character commit hash must be recorded in every generated task's metadata.

The original repository must pass its existing tests before task generation begins.

## 3. Processing Pipeline

### 3.1 Repository Management

The Repository Manager clones the selected repository, checks out the starting commit, installs dependencies, verifies the working tree, and executes the original test suite.

It establishes an immutable baseline for all generated tasks.

### 3.2 Repository Intelligence

The Repository Intelligence Engine analyzes:
- Source code.
- Public interfaces.
- Existing functionality.
- Project dependencies.
- Test coverage.
- Architecture and module relationships.
- Relevant documentation.

The results are stored in a structured repository analysis report.

### 3.3 Feature Discovery

The Feature Discovery Engine identifies potential additions to the existing software.

Candidates are evaluated for:
- Novelty.
- Feasibility.
- Practical relevance.
- Testability.
- Implementation complexity.
- Independence.

Bug fixes, existing functionality, trivial changes, and duplicate tasks are rejected.

Five substantively different feature opportunities are selected.

### 3.4 Task Generation

The local AI engine transforms selected opportunities into detailed software engineering requirements.

Every task includes:
- Feature objective.
- Problem statement.
- Expected behavior.
- Implementation requirements.
- Acceptance criteria.
- Edge cases.
- Technical constraints.

The requirements are saved as instruction.md.

### 3.5 Test Generation

The Test Generation Engine creates feature-specific tests and regression test references.

The generated tests must establish two conditions:

1. New feature tests fail against the untouched baseline.
2. Existing regression tests continue passing.

Test execution, rather than AI-generated assertions alone, determines whether these conditions hold.

### 3.6 Reference Implementation

The Reference Solution Engine generates the implementation for each feature.

Changes are applied in isolated worktrees.

Each solution must:
- Satisfy the feature requirements.
- Pass all feature tests.
- Preserve existing behavior.
- Build successfully.
- Produce a reproducible unified patch.

### 3.7 Harbor Packaging

Every generated task is packaged according to Harbor 0.25.x specifications.

Each package contains:
- instruction.md
- solution/
- tests/
- environment/
- task.toml

The original repository commit and required execution environment are preserved.

### 3.8 Automated Evaluation

Harbor executes two validation passes.

NOP:
The original repository remains unchanged. Feature tests are expected to fail while regression tests pass. Expected reward: 0.0.

Oracle:
The reference implementation is applied. Feature tests and regression tests must pass. Expected reward: 1.0.

Results are collected from actual Harbor executions.

### 3.9 Reporting

The Evaluation Engine consolidates:
- Task generation results.
- Task quality checks.
- NOP execution results.
- Oracle execution results.
- Test failures.
- Execution metrics.
- Environmental failures.
- Validation evidence.

A final report is generated for submission.

## 4. Technology Architecture

Core orchestration: Python.

AI inference: Ollama with a locally installed coding model.

Target repository: TypeScript / Zod.

Package management: pnpm.

Testing: Vitest.

Version control: Git.

Containerization: Docker.

Task framework: Harbor 0.25.x.

All core processing is designed for local execution without paid AI APIs.

## 5. Task Variation Strategy

The system must generate five different feature-development tasks from one repository.

Task variation is determined by differences in expected behavior, requirements, rules, and software interactions.

Simple rewording, renaming, or minor parameter changes do not qualify as meaningful variation.

Each task is independently packaged and validated.

## 6. Reproducibility

Every task must preserve:
- Original repository URL.
- Complete base commit hash.
- Dependency configuration.
- Execution instructions.
- Docker environment.
- Reference implementation.
- Test definitions.

The original baseline must remain unchanged.

## 7. Success Criteria

The pipeline is successful when:
1. Five distinct feature tasks are generated.
2. Each task follows the Harbor package specification.
3. Every NOP evaluation produces the expected baseline result.
4. Every Oracle evaluation produces the expected reference result.
5. Existing regression tests remain successful.
6. All execution evidence is retained.
7. The complete pipeline can be reproduced from documented instructions.

## 8. Project Objective

N01 demonstrates an automated and reproducible method for transforming real software repositories into independently testable software engineering benchmarks.

The system prioritizes meaningful feature development, automated correctness verification, and repeatable execution.
