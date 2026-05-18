package cim.authz

import rego.v1

# ============================================================================
# CIM ABAC Policy — field-level access control for entity data portals
#
# Input expected:
#   input.entity  — entity ID (e.g., "tso_a")
#   input.query   — raw GraphQL query string
#   input.schema  — GraphQL schema text (cim.graphql)
#
# Data expected (from sharing_agreements.json bundled as OPA data):
#   data.sharing_agreements.<entity>.<CIMClass>.allowed_fields
#   data.sharing_agreements.<entity>.<CIMClass>.allowed_queries
#   data.sharing_agreements.<entity>.<CIMClass>.aggregation_required
#   data.sharing_agreements.<entity>.<CIMClass>.min_group_size
#   data.sharing_agreements.<entity>.<CIMClass>.precision
# ============================================================================

# Default deny
default allow := false

# Allow if: entity has a sharing agreement, and every queried field is permitted
allow if {
    # Entity must exist in sharing agreements
    data.sharing_agreements[input.entity]

    # Must have at least one queried field (not an empty query)
    count(queried_fields) > 0

    # Every queried field must be allowed by the sharing agreement
    every field_ref in queried_fields {
        field_allowed(field_ref)
    }

    # Every top-level query must be in the entity's allowed_queries
    every q in top_level_queries {
        query_allowed(q.Name)
    }
}

# A field is allowed if it appears in the entity's sharing agreement for that CIM type
field_allowed(field_ref) if {
    agreement := data.sharing_agreements[input.entity][field_ref.type]
    field_ref.field in agreement.allowed_fields
}

# A query name is allowed if it appears in any of the entity's type agreements
query_allowed(qname) if {
    some cim_type
    agreement := data.sharing_agreements[input.entity][cim_type]
    qname in agreement.allowed_queries
}

# ============================================================================
# Decision metadata — returned alongside allow/deny
# Tells the portal HOW to serve the data (aggregation, privacy rules)
# ============================================================================

# Collect aggregation requirements per CIM type that appears in the query
aggregation_config[cim_type] := config if {
    some field_ref in queried_fields
    cim_type := field_ref.type
    agreement := data.sharing_agreements[input.entity][cim_type]
    config := {
        "aggregation_required": agreement.aggregation_required,
        "min_group_size": agreement.min_group_size,
        "precision": agreement.precision,
        "allowed_fields": agreement.allowed_fields,
    }
}

# Convenience: is any aggregation required across all queried types?
any_aggregation_required if {
    some cim_type
    aggregation_config[cim_type].aggregation_required == true
}

# List of denied fields (for error messages)
denied_fields contains field_ref if {
    some field_ref in queried_fields
    not field_allowed(field_ref)
}
