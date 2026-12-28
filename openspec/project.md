# Project Context

## Purpose
Lich is an AI-ready full-stack project toolkit by DoTech: a Python CLI (`lich`, on PyPI) plus a cookiecutter template that
generates a FastAPI backend, Next.js/Astro frontends and Docker/Ansible deploy. A built-in MCP server (52 tools) lets AI
assistants drive the same commands. v2 turns it from a copy-in generator into a framework (see change `add-lich-core`).

## Tech Stack
- CLI: Python 3.10+, Typer, FastMCP (`mcp>=0.1.0,<2`); source in `cli/`
- Template: cookiecutter, FastAPI, Pydantic v2, SQLAlchemy/asyncpg or Beanie (Mongo), Redis; source in `template/`
- Docs: MkDocs Material in `site-docs/`, deployed to GitHub Pages by `.github/workflows/docs.yml`
- CI: `ci.yml`, `e2e.yml` (golden-path matrix: `postgresql+jwt_builtin`, `mongodb+none`), `release.yml`, `publish.yml`

## Project Conventions
- Tests first; every change keeps both e2e matrix legs green. Latest release 1.15.3.
- Ruff for lint. Subprocesses use `asyncio.create_subprocess_exec` only (never a shell string).
- Commits are authored by Babak only: no Claude co-author or session trailers.
- Frozen cross-plan interfaces live in `docs/superpowers/plans/2026-07-10-CONTRACTS.md`; a task that contradicts them is wrong.
- Detailed task-level plans live in `docs/superpowers/plans/`; OpenSpec holds the requirements, those plans hold the how.

## Domain Context
v1 projects (FairBroker, BabakAcademy) are copy-in and grandfathered; they must keep working untouched.
