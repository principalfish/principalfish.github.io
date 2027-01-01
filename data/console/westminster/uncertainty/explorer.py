"""Westminster's simulation explorer, on the shared routes."""

from __future__ import annotations

from flask import Blueprint

from console.shared.uncertainty.explorer import register_explorer_routes
from console.westminster.uncertainty.runs import WESTMINSTER_UNCERTAINTY

bp = Blueprint("uncertainty_explorer", __name__)

register_explorer_routes(bp, WESTMINSTER_UNCERTAINTY)
