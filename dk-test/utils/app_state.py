"""Shared application state, accessible across all features."""

import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return True if running as a PyInstaller-frozen executable."""
    return getattr(sys, "frozen", False)


def get_app_root() -> Path:
    """Return the application root directory.

    In development: the dk-test/ package directory.
    In frozen exe: the directory containing the executable.
    """
    if is_frozen():
        return Path(sys.executable).parent
    # Running from source: this file is dk-test/utils/app_state.py, root is 2 levels up
    return Path(__file__).resolve().parent.parent


class AppState:
    """Singleton app state for sharing data between feature modules."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init()
        return cls._instance

    def _init(self):
        self.current_model_path: str = ""
        self.current_model_names: dict[int, str] = {}
        self.current_model_task: str = ""
        self.work_dir: str = ""
