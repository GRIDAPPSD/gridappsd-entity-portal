package cim.authz

import rego.v1

# ============================================================================
# GraphQL AST helpers
# Extracts queried fields and query names from a parsed GraphQL AST.
# Uses the same walk() + SelectionSet pattern from the OPA GraphQL tutorial.
# ============================================================================

# Parse the incoming GraphQL query against our schema.
# Returns the AST if valid, undefined if schema validation fails.
query_ast := graphql.parse(input.query, input.schema)[0]

# Collect all top-level query operations by name (e.g., "powerElectronicsConnections")
top_level_queries contains q if {
    some q
    walk(query_ast, [_, q])
    q.Name
    q.SelectionSet
    count(q.SelectionSet) > 0
    # Must be a direct child of the query root
    is_top_level_query(q.Name)
}

# Check if a query name is one of our defined Query type fields
is_top_level_query(name) if name == "powerElectronicsConnections"
is_top_level_query(name) if name == "capacitySummary"

# Collect all field names selected anywhere in the query.
# Returns set of {"query": <query_name>, "type": <cim_type>, "field": <field_name>}
queried_fields contains field_ref if {
    some node
    walk(query_ast, [_, node])
    node.Name
    node.SelectionSet
    is_top_level_query(node.Name)
    some sel in node.SelectionSet
    sel.Name
    field_ref := {
        "query": node.Name,
        "type": query_to_type(node.Name),
        "field": sel.Name,
    }
}

# Also capture nested selection sets (e.g., powerElectronicsUnits { maxP })
queried_fields contains field_ref if {
    some node
    walk(query_ast, [_, node])
    node.Name == "powerElectronicsUnits"
    node.SelectionSet
    some sel in node.SelectionSet
    sel.Name
    field_ref := {
        "query": "powerElectronicsConnections",
        "type": "PowerElectronicsUnit",
        "field": sel.Name,
    }
}

# Map query operation names to CIM type names for agreement lookup
query_to_type(qname) := "PowerElectronicsConnection" if qname == "powerElectronicsConnections"
query_to_type(qname) := "PowerElectronicsConnection" if qname == "capacitySummary"
