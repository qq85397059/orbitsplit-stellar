#!/usr/bin/env python3
"""One-command demo: python3 demo.py [--total 12.5]"""
import sys

from orbitsplit.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["demo", *sys.argv[1:]]))
