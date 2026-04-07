from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from typing import Sequence

from esbmc_linter import __version__

ESBMC_INSTALL_HELP = """\
esbmc not found on PATH.

Install ESBMC using one of:
  Ubuntu PPA:       sudo add-apt-repository ppa:esbmc/esbmc && sudo apt install esbmc
  GitHub releases:  https://github.com/esbmc/esbmc/releases
  Build from source: https://esbmc.github.io/docs/development/building
"""


def find_esbmc() -> str | None:
    """Return the path to the esbmc binary, or None if not found."""
    esbmc_path = os.environ.get("ESBMC_PATH")
    if esbmc_path and os.path.isfile(esbmc_path) and os.access(esbmc_path, os.X_OK):
        return esbmc_path
    return shutil.which("esbmc")


def _flag_name(token: str) -> str | None:
    """Extract the flag name from a CLI token, e.g. '--unwind' -> 'unwind'."""
    if token.startswith("--"):
        return token.lstrip("-").split("=", 1)[0]
    return None


def add_if_missing(
    args: list[str],
    flag: str,
    value: str | None = None,
) -> list[str]:
    """Append ``--flag [value]`` only when the user hasn't already set it."""
    name = flag.lstrip("-")
    for token in args:
        if _flag_name(token) == name:
            return args
    args = [*args, flag]
    if value is not None:
        args.append(value)
    return args


def run_esbmc(
    esbmc_bin: str,
    filepath: str,
    extra_args: list[str],
) -> int:
    """Run esbmc on a single file. Returns the process exit code."""
    cmd = [esbmc_bin, filepath, *extra_args]
    try:
        result = subprocess.run(cmd, capture_output=False, check=False)
        return result.returncode
    except OSError as exc:
        print(f"esbmc-linter: failed to execute esbmc: {exc}", file=sys.stderr)
        return 1


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="esbmc-lint",
        description="Pre-commit hook wrapper for ESBMC model checker",
        add_help=False,
    )
    parser.add_argument(
        "--version",
        action="store_true",
        default=False,
        help="Show esbmc-linter and esbmc versions",
    )
    parser.add_argument(
        "--esbmc-path",
        default=None,
        help="Explicit path to the esbmc binary",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]

    parser = build_arg_parser()
    known, remaining = parser.parse_known_args(argv)

    if known.esbmc_path:
        os.environ["ESBMC_PATH"] = known.esbmc_path

    esbmc_bin = find_esbmc()

    if known.version:
        print(f"esbmc-linter {__version__}")
        if esbmc_bin:
            subprocess.run([esbmc_bin, "--version"], check=False)
        else:
            print("esbmc: not found")
        return 0

    if esbmc_bin is None:
        print(ESBMC_INSTALL_HELP, file=sys.stderr)
        return 1

    files: list[str] = []
    esbmc_args: list[str] = []

    for arg in remaining:
        if os.path.isfile(arg):
            files.append(arg)
        else:
            esbmc_args.append(arg)

    if not files:
        return 0

    esbmc_args = add_if_missing(esbmc_args, "--incremental-bmc")
    esbmc_args = add_if_missing(esbmc_args, "--unwind", "5")
    esbmc_args = add_if_missing(esbmc_args, "--timeout", "60")

    ret = 0
    for filepath in files:
        rc = run_esbmc(esbmc_bin, filepath, esbmc_args)
        if rc != 0:
            ret = 1

    return ret


if __name__ == "__main__":
    raise SystemExit(main())
