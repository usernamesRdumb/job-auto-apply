import os
import sys


def _is_frozen() -> bool:
    return getattr(sys, "frozen", False)


def app_root() -> str:
    """Directory containing the exe (frozen) or the project root (script)."""
    if _is_frozen():
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def data_dir() -> str:
    """Path to the data/ directory, creating it if needed."""
    path = os.path.join(app_root(), "data")
    os.makedirs(path, exist_ok=True)
    return path
