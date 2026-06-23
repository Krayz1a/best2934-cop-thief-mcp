"""Version tracking and startup compatibility check (assignment §8.1).

Both the code and the configuration carry an explicit version starting at
``1.00``. At startup the application validates that the loaded config's major
version matches the code's, failing loudly on a mismatch.
"""
from __future__ import annotations

from typing import Any

from ..constants import PROJECT_VERSION

__version__ = PROJECT_VERSION


class VersionMismatchError(RuntimeError):
    """Raised when a config file's major version is incompatible with the code."""


def _major(version: str) -> str:
    return str(version).split(".")[0]


def check_config_version(cfg: dict[str, Any], *, code_version: str = __version__) -> str:
    """Validate ``cfg['version']`` against the code version.

    Returns the config version on success; raises ``VersionMismatchError`` if the
    major versions differ. A missing config version is treated as ``"1.00"`` for
    backward compatibility.
    """
    cfg_version = str(cfg.get("version", "1.00"))
    if _major(cfg_version) != _major(code_version):
        raise VersionMismatchError(
            f"config version {cfg_version} is incompatible with code version {code_version}"
        )
    return cfg_version
