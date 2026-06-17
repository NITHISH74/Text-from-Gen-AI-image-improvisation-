"""TAGAN public API."""

from tagan.client import TAGAN
from tagan.core.analyzer import analyze_creative


def fix_creative(*args, **kwargs):
    """Run TAGAN's complete validation and auto-fix pipeline."""

    from tagan.auto_fix.engine import fix_creative as _fix_creative

    return _fix_creative(*args, **kwargs)


def fix(*args, **kwargs):
    """Alias for fix_creative."""

    return fix_creative(*args, **kwargs)

__all__ = ["TAGAN", "analyze_creative", "fix", "fix_creative"]
