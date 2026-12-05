"""Earthwatch advanced intelligence modules.

The package implements explainable, deterministic MVP versions of the five
wildfire-lifecycle modules described in the project extension:

* temporal intelligence (persistent tracks and evolution)
* fire-risk susceptibility mapping
* smoke transport and health exposure
* post-fire recovery, rehabilitation and prevention
* multi-incident rescue prioritisation and resource allocation

All modules share the existing SQLite database, P2/P3 services and operational
incident registry.  Forecast polygons, susceptibility indices and relative
smoke indices are never presented as verified observations or probabilities.
"""

from .contracts import MODEL_VERSION, envelope

__all__ = ["MODEL_VERSION", "envelope"]
