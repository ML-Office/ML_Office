"""MLOps_Fapi package - reworked from previous `app/` package.

Expose submodules for easier imports.
"""
from . import monitoring
from .schema import PredictRequest
from . import db

__all__ = ["monitoring", "PredictRequest", "db"]
