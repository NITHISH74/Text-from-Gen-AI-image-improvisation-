"""Runtime capability detection and backend selection for TAGAN."""

from tagan.runtime.backend_selector import BackendSelection, select_backend
from tagan.runtime.system_detector import SystemCapabilityReport, detect_system_capabilities

__all__ = [
    "BackendSelection",
    "SystemCapabilityReport",
    "detect_system_capabilities",
    "select_backend",
]
