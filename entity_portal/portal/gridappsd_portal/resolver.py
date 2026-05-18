"""Generic cimgraph resolver — translates (CIM class, fields) into JSON results.

Works against a DistributedArea.graph dict of in-memory CIM dataclass objects.
No GraphQL library needed; this is pure Python introspection via getattr.
"""

import importlib
import logging
from typing import Any

_log = logging.getLogger(__name__)


def get_cim_module(cim_profile: str = "cimhub_ufls"):
    """Import and return the CIM dataclass module for the given profile."""
    return importlib.import_module(f"cimgraph.data_profile.{cim_profile}")


def resolve_class(graph: dict, cim_module, cim_class_name: str,
                  fields: list[str]) -> dict[str, dict[str, Any]]:
    """
    Resolve all objects of a CIM class from the in-memory graph.

    Args:
        graph: DistributedArea.graph — dict[CIMClass, dict[uuid, CIMObject]]
        cim_module: the cim dataclass module (e.g., cimgraph.data_profile.cimhub_ufls)
        cim_class_name: string name of the CIM class (e.g., "PowerElectronicsConnection")
        fields: list of attribute names to extract

    Returns:
        dict mapping mRID → {field: value, ...} for each object of that class
    """
    cim_class = getattr(cim_module, cim_class_name, None)
    if cim_class is None:
        _log.warning("CIM class %s not found in profile", cim_class_name)
        return {}

    objects = graph.get(cim_class, {})
    results = {}
    for uuid, obj in objects.items():
        record = {}
        for field in fields:
            val = getattr(obj, field, None)
            record[field] = _serialize(val)
        results[str(uuid)] = record

    _log.debug("Resolved %d objects of %s", len(results), cim_class_name)
    return results


def resolve_related(graph: dict, cim_module, parent_class_name: str,
                    relation_attr: str, child_class_name: str,
                    child_fields: list[str]) -> dict[str, list[dict[str, Any]]]:
    """
    Resolve a one-to-many relation from parent objects to child objects.

    Example: PowerElectronicsConnection → PowerElectronicsUnit via
             the PowerElectronicsUnit.PowerElectronicsConnection back-reference.

    Args:
        graph: DistributedArea.graph
        cim_module: CIM dataclass module
        parent_class_name: "PowerElectronicsConnection"
        relation_attr: attribute on the child that references the parent
                       (e.g., "PowerElectronicsConnection")
        child_class_name: "PowerElectronicsUnit" (or subclasses)
        child_fields: fields to extract from each child

    Returns:
        dict mapping parent mRID → [list of child records]
    """
    parent_class = getattr(cim_module, parent_class_name, None)
    if parent_class is None:
        return {}

    # Collect all unit subclasses that might be in the graph
    unit_classes = _get_subclasses(cim_module, child_class_name)

    parent_objects = graph.get(parent_class, {})
    result: dict[str, list[dict[str, Any]]] = {uuid: [] for uuid in parent_objects}

    for unit_class in unit_classes:
        for _uuid, unit in graph.get(unit_class, {}).items():
            parent_ref = getattr(unit, relation_attr, None)
            if parent_ref is None:
                continue
            parent_mrid = getattr(parent_ref, "mRID", None) if not isinstance(parent_ref, str) else parent_ref
            if parent_mrid in result:
                record = {"unitType": unit_class.__name__}
                for field in child_fields:
                    if field == "unitType":
                        continue
                    record[field] = _serialize(getattr(unit, field, None))
                result[parent_mrid].append(record)

    return result


def _get_subclasses(cim_module, base_class_name: str) -> list:
    """Get the base class and known subclasses from the CIM module."""
    base = getattr(cim_module, base_class_name, None)
    if base is None:
        return []

    classes = [base]
    # Check for known PE unit subclasses
    for subname in ("PhotovoltaicUnit", "BatteryUnit", "PowerElectronicsWindUnit"):
        sub = getattr(cim_module, subname, None)
        if sub is not None:
            classes.append(sub)
    return classes


def _serialize(val: Any) -> Any:
    """Convert a CIM attribute value to a JSON-safe type."""
    if val is None:
        return None
    if isinstance(val, (str, int, float, bool)):
        return val
    if hasattr(val, "mRID"):
        return val.mRID
    if hasattr(val, "value"):
        return val.value
    return str(val)
