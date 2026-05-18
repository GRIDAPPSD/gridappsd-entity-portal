"""Aggregation and privacy transforms for portal query results.

Applies k-anonymity thresholds, numerical aggregation (sum, count),
and precision rounding based on OPA sharing agreement metadata.
"""

import logging
import math
from typing import Any

from entity_portal.portal.gridappsd_fastapi_portal.models import AggregationConfig

_log = logging.getLogger(__name__)


class InsufficientDataError(Exception):
    """Raised when query results don't meet k-anonymity threshold."""
    pass


def aggregate_results(raw_results: dict[str, dict[str, Any]],
                      config: AggregationConfig) -> dict[str, Any]:
    """
    Aggregate raw per-object results into summary statistics.

    Args:
        raw_results: {mRID: {field: value, ...}, ...}
        config: aggregation rules from OPA decision

    Returns:
        Aggregated dict with totals and counts.

    Raises:
        InsufficientDataError: if fewer objects than min_group_size
    """
    if not raw_results:
        return {"device_count": 0}

    if len(raw_results) < config.min_group_size:
        raise InsufficientDataError(
            f"Only {len(raw_results)} devices, need at least {config.min_group_size} "
            f"for k-anonymity threshold"
        )

    numeric_fields = _find_numeric_fields(raw_results)
    aggregated: dict[str, Any] = {}

    for field in numeric_fields:
        values = [
            r[field] for r in raw_results.values()
            if r.get(field) is not None and isinstance(r[field], (int, float))
        ]
        if values:
            total = sum(values)
            precision = config.precision.get(field, 1)
            aggregated[f"total_{field}"] = round_to_precision(total, precision)

    aggregated["device_count"] = len(raw_results)
    return aggregated


def aggregate_nested(parent_results: dict[str, dict],
                     child_results: dict[str, list[dict]],
                     child_config: AggregationConfig) -> dict[str, Any]:
    """
    Aggregate child objects (e.g., PowerElectronicsUnits) across all parents.

    Args:
        parent_results: {parent_mRID: {field: value, ...}}
        child_results: {parent_mRID: [{child_field: value, ...}, ...]}
        child_config: aggregation rules for the child type

    Returns:
        Aggregated dict with totals from child objects.
    """
    all_children = []
    for children in child_results.values():
        all_children.extend(children)

    if not all_children:
        return {"unit_count": 0}

    if len(all_children) < child_config.min_group_size:
        raise InsufficientDataError(
            f"Only {len(all_children)} units, need at least {child_config.min_group_size}"
        )

    # Flatten into {mRID_or_index: record} format for aggregate_results
    flat = {str(i): child for i, child in enumerate(all_children)}
    result = aggregate_results(flat, child_config)
    result["unit_count"] = len(all_children)
    return result


def round_to_precision(value: float, precision: int) -> float:
    """Round a value to the nearest precision step.

    Example: round_to_precision(12345, 10000) → 10000.0
             round_to_precision(12345, 1) → 12345.0
    """
    if precision <= 1:
        return float(value)
    return float(math.floor(value / precision) * precision)


def _find_numeric_fields(results: dict[str, dict]) -> list[str]:
    """Identify fields that contain numeric values."""
    if not results:
        return []
    sample = next(iter(results.values()))
    return [
        f for f, v in sample.items()
        if isinstance(v, (int, float))
    ]
