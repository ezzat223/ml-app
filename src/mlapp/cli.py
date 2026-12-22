"""Commands used by the pipelines and by the model download init container."""

import argparse
import json
import os
import sys
from pathlib import Path

from mlapp.gate import check
from mlapp.registry import NexusModels, RegistryError


def _registry() -> NexusModels:
    env = os.environ
    return NexusModels(env["NEXUS_URL"], env["NEXUS_USER"], env["NEXUS_PASSWORD"])


def _train(args: argparse.Namespace) -> int:
    from mlapp.model import save_bundle, train  # scikit-learn is slow to import

    print(save_bundle(train(), args.out))
    return 0


def _gate(args: argparse.Namespace) -> int:
    champion = json.loads(args.champion.read_text()) if args.champion else None
    result = check(json.loads(args.metrics.read_text()), champion)
    for warning in result.warnings:
        print(f"WARNING: {warning}")
    for reason in result.reasons:
        print(f"FAILED: {reason}")
    print("model gate:", "PASSED" if result.passed else "FAILED")
    return 0 if result.passed else 1


def _publish(args: argparse.Namespace) -> int:
    print(_registry().publish(args.repo, args.version, args.dir))
    return 0


def _fetch(args: argparse.Namespace) -> int:
    print(_registry().fetch(args.repo, args.version, args.out, args.sha256))
    return 0


def _promote(args: argparse.Namespace) -> int:
    print(_registry().promote(args.version))
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mlapp")
    commands = parser.add_subparsers(required=True)

    train = commands.add_parser("train")
    train.add_argument("--out", type=Path, required=True)
    train.set_defaults(run=_train)

    gate = commands.add_parser("gate")
    gate.add_argument("--metrics", type=Path, required=True)
    gate.add_argument("--champion", type=Path)
    gate.set_defaults(run=_gate)

    publish = commands.add_parser("publish")
    publish.add_argument("--repo", required=True)
    publish.add_argument("--version", required=True)
    publish.add_argument("--dir", type=Path, required=True)
    publish.set_defaults(run=_publish)

    fetch = commands.add_parser("fetch")
    fetch.add_argument("--repo", required=True)
    fetch.add_argument("--version", required=True)
    fetch.add_argument("--out", type=Path, required=True)
    fetch.add_argument("--sha256")
    fetch.set_defaults(run=_fetch)

    promote = commands.add_parser("promote")
    promote.add_argument("--version", required=True)
    promote.set_defaults(run=_promote)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return args.run(args)
    except (RegistryError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
