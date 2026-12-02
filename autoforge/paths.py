#!/usr/bin/env python3
"""Resolve build artefacts whose names were fixed to the Windows layout.

The controller's own drivers (bootstrap, iterate, acceptance, extension/multilingual tests,
external evaluation) referenced ``target/release/autoforge.exe`` and
``runtime/julia-1.13.3/bin/julia.exe`` directly. A Linux build produces ``autoforge`` and
``julia`` instead, so resolution tries both names and keeps the Windows spelling as the
fallback for error messages.

Platform selection rule:
- On POSIX systems: prefer the native extensionless executable (e.g. ``autoforge``, ``julia``).
- On Windows: prefer the ``.exe`` version (e.g. ``autoforge.exe``, ``julia.exe``).
- Either spelling alone still works if the other is missing.
- If neither file exists, return the ``.exe`` fallback for diagnostics on every platform.
"""
from __future__ import annotations

import os
from pathlib import Path


def _resolve_binary(base: Path, native_name: str, windows_name: str) -> Path:
    """Resolve a binary preferring native extension on POSIX, .exe on Windows.

    If neither exists, returns the .exe version for diagnostics.
    """
    is_windows = os.name == "nt"

    # Ensure we work with the actual file names (with or without .exe)
    # native_name is expected to be the base name (e.g. 'autoforge', 'julia')
    # windows_name is expected to be the name with .exe (e.g. 'autoforge.exe', 'julia.exe')

    native_path = base / native_name
    windows_ext_path = base / windows_name

    if is_windows:
        # On Windows, prefer .exe first
        if windows_ext_path.is_file():
            return windows_ext_path
        if native_path.is_file():
            return native_path
    else:
        # On POSIX, prefer extensionless first
        if native_path.is_file():
            return native_path
        if windows_ext_path.is_file():
            return windows_ext_path

    # If neither exists, return the .exe fallback for diagnostics
    return windows_ext_path


def release_binary(project: Path) -> Path:
    base = Path(project) / "target" / "release"
    return _resolve_binary(base, "autoforge", "autoforge.exe")


def julia_binary(project: Path) -> Path:
    base = Path(project) / "runtime" / "julia-1.13.3" / "bin"
    return _resolve_binary(base, "julia", "julia.exe")
