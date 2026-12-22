"""Runs a command given by the user."""

import subprocess
import sys


def run() -> None:
    subprocess.run(sys.argv[1], shell=True)
