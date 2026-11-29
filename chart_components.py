"""Streamlit custom-component declaration for the factor chart."""

from pathlib import Path

import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent

factor_chart = components.declare_component(
    "factor_chart",
    path=str(ROOT / "factor_component"),
)
