"""Router registration for the Kontext API application."""

from __future__ import annotations

from fastapi import FastAPI


def register_local_platform_routers(app: FastAPI) -> None:
    """Register the local platform contract routers.

    Capability-gated surfaces (model connections, python environment) are
    mounted only when the active runtime profile advertises the matching
    :class:`~kontext.common.SiteFeature`. A disabled surface is then genuinely
    absent from the API (404), not merely hidden in the frontend.
    """
    from kontext.common import SiteFeature
    from kontext.runtime.profiles import get_runtime_profile

    from .routers import (
        host,
        local_settings,
        model_connections,
        projects,
        python_environment,
        setup,
    )

    profile = get_runtime_profile()

    app.include_router(host.router)
    if profile.has_feature(SiteFeature.MODEL_CONNECTIONS):
        app.include_router(model_connections.router, tags=["ModelConnections"])
    if profile.has_feature(SiteFeature.PYTHON_ENVIRONMENT):
        app.include_router(python_environment.router, tags=["Account"])
    app.include_router(local_settings.router, tags=["Settings"])
    app.include_router(projects.router)
    app.include_router(setup.router)


def register_standard_api_routers(app: FastAPI) -> None:
    """Register the API routers shared by hosted and local entrypoints."""
    from .routers import (
        catalog,
        chats,
        files,
        health,
        job_runs,
        jobs,
        okf,
        query,
        query_sessions,
        runs,
    )

    app.include_router(health.router, tags=["Health"])
    app.include_router(catalog.router, prefix="/catalog", tags=["Catalog"])
    app.include_router(okf.router, prefix="/catalog/okf", tags=["Catalog"])
    app.include_router(query.router, prefix="/query", tags=["Data"])
    app.include_router(query_sessions.router, prefix="/session", tags=["Data"])
    app.include_router(files.router, prefix="/file", tags=["Files"])
    app.include_router(jobs.router, prefix="/jobs", tags=["Jobs"])
    app.include_router(job_runs.router, prefix="/job-runs", tags=["Jobs"])
    app.include_router(runs.router, prefix="/runs", tags=["Runs"])
    app.include_router(chats.router, prefix="/ai", tags=["AI"])
