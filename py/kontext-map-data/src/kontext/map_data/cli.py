from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .acquisition import (
    AcquisitionError,
    build_plan,
    download_source,
    prepare_workspace,
    run_all_steps,
    source_summary,
    stage_source,
)
from .manifest import ManifestError, load_manifest
from .paths import DataPaths
from .processing import ProcessingError, build_source
from .publish import PublishingError, compute_data_digest, publish_assets
from .workspace import default_manifest_path, resolve_workspace_root


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()
    workspace_root = resolve_workspace_root(Path(args.root).resolve())
    paths = DataPaths.from_root(workspace_root)
    manifest_path = default_manifest_path()

    try:
        manifest = load_manifest(manifest_path)
        return args.handler(args, paths, manifest)
    except (ManifestError, AcquisitionError, ProcessingError, PublishingError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Kontext-Viz data preparation CLI")
    parser.add_argument(
        "--root",
        default=".",
        help="Workspace root containing the shared data/ directory; defaults to the current working directory.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    sources_parser = subparsers.add_parser("sources", help="List configured data sources.")
    sources_parser.set_defaults(handler=_handle_sources)

    verify_parser = subparsers.add_parser("verify-manifest", help="Validate the source manifest.")
    verify_parser.set_defaults(handler=_handle_verify_manifest)

    prepare_parser = subparsers.add_parser("prepare", help="Create local data directories.")
    prepare_parser.set_defaults(handler=_handle_prepare)

    download_parser = subparsers.add_parser(
        "download", help="Download configured archives for a source."
    )
    download_parser.add_argument(
        "--source", required=True, help="Source code to download, such as au."
    )
    download_parser.set_defaults(handler=_handle_download)

    stage_parser = subparsers.add_parser("stage", help="Extract downloaded archives for a source.")
    stage_parser.add_argument("--source", required=True, help="Source code to stage, such as au.")
    stage_parser.set_defaults(handler=_handle_stage)

    build_parser = subparsers.add_parser(
        "build", help="Transform staged shapefiles into processed TopoJSON artifacts."
    )
    build_parser.add_argument("--source", required=True, help="Source code to build, such as au.")
    build_parser.set_defaults(handler=_handle_build)

    plan_parser = subparsers.add_parser("plan", help="Show the build plan for a source.")
    plan_parser.add_argument("--source", required=True, help="Source code to inspect, such as au.")
    plan_parser.set_defaults(handler=_handle_plan)

    run_all_parser = subparsers.add_parser(
        "run-all", help="Run prepare, download, stage, and plan for a source."
    )
    run_all_parser.add_argument(
        "--source", required=True, help="Source code to execute end-to-end, such as au."
    )
    run_all_parser.set_defaults(handler=_handle_run_all)

    digest_parser = subparsers.add_parser(
        "digest", help="Aggregate digest of all processed level etags."
    )
    digest_parser.add_argument(
        "--source",
        action="append",
        help="Optional source code (repeatable); defaults to all sources.",
    )
    digest_parser.set_defaults(handler=_handle_digest)

    publish_parser = subparsers.add_parser(
        "publish-assets",
        help="Write gzipped topology assets and the release manifest for map-data releases.",
    )
    publish_parser.add_argument(
        "--map-data-version",
        required=True,
        type=int,
        help="Version number recorded in the published manifest (e.g. 3 for map-data-v3).",
    )
    publish_parser.add_argument(
        "--source",
        action="append",
        help="Optional source code to publish (repeatable); defaults to all sources.",
    )
    publish_parser.set_defaults(handler=_handle_publish_assets)
    return parser


def _handle_sources(_args: argparse.Namespace, _paths: DataPaths, manifest) -> int:
    summaries = [source_summary(source) for source in manifest.sources]
    print(json.dumps(summaries, indent=2))
    return 0


def _handle_verify_manifest(_args: argparse.Namespace, _paths: DataPaths, manifest) -> int:
    print(
        json.dumps(
            {
                "status": "ok",
                "schema_version": manifest.contract.schema_version,
                "sources": [source.code for source in manifest.sources],
            },
            indent=2,
        )
    )
    return 0


def _handle_prepare(_args: argparse.Namespace, paths: DataPaths, _manifest) -> int:
    prepare_workspace(paths)
    print(
        json.dumps(
            {
                "status": "ok",
                "directories": [str(paths.raw), str(paths.staged), str(paths.processed)],
            },
            indent=2,
        )
    )
    return 0


def _handle_download(args: argparse.Namespace, paths: DataPaths, manifest) -> int:
    downloaded = download_source(paths, manifest, args.source)
    print(
        json.dumps(
            {"source": args.source, "downloaded": [str(path) for path in downloaded]}, indent=2
        )
    )
    return 0


def _handle_stage(args: argparse.Namespace, paths: DataPaths, manifest) -> int:
    staged = stage_source(paths, manifest, args.source)
    print(json.dumps({"source": args.source, "staged": [str(path) for path in staged]}, indent=2))
    return 0


def _handle_build(args: argparse.Namespace, paths: DataPaths, manifest) -> int:
    processed = build_source(paths, manifest, args.source)
    print(
        json.dumps(
            {"source": args.source, "processed": [str(path) for path in processed]}, indent=2
        )
    )
    return 0


def _handle_plan(args: argparse.Namespace, paths: DataPaths, manifest) -> int:
    print(json.dumps(build_plan(paths, manifest, args.source), indent=2))
    return 0


def _handle_run_all(args: argparse.Namespace, paths: DataPaths, manifest) -> int:
    print(json.dumps(run_all_steps(paths, manifest, args.source), indent=2))
    return 0


def _handle_digest(args: argparse.Namespace, paths: DataPaths, manifest) -> int:
    print(
        json.dumps(
            {"digest": compute_data_digest(paths, manifest, source_codes=args.source)},
            indent=2,
        )
    )
    return 0


def _handle_publish_assets(args: argparse.Namespace, paths: DataPaths, manifest) -> int:
    manifest_path = publish_assets(
        paths,
        manifest,
        map_data_version=args.map_data_version,
        source_codes=args.source,
    )
    published = json.loads(manifest_path.read_text(encoding="utf-8"))
    print(
        json.dumps(
            {
                "manifest": str(manifest_path),
                "map_data_version": published["map_data_version"],
                "digest": published["digest"],
                "levels": sorted(published["levels"].keys()),
            },
            indent=2,
        )
    )
    return 0
