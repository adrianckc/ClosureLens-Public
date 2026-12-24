"""Review normalized synthetic evidence locally. No network or action client."""

from .core import RELEASE as __version__
from .core import Case, analyze

__all__ = ["Case", "__version__", "analyze"]
