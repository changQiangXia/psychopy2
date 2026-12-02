"""Compatibility entry point for the refactored Grad-CPT application."""

from __future__ import annotations

from cpt_project.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
