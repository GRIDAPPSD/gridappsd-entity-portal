"""Pydantic models for portal request/response types."""

from pydantic import BaseModel


class GraphQLRequest(BaseModel):
    """Incoming GraphQL query from an external user."""
    query: str
    variables: dict | None = None


class OPAInput(BaseModel):
    """Input sent to OPA for policy evaluation."""
    entity: str
    query: str
    schema_: str  # renamed to avoid pydantic conflict

    def to_opa_payload(self) -> dict:
        return {
            "input": {
                "entity": self.entity,
                "query": self.query,
                "schema": self.schema_,
            }
        }


class AggregationConfig(BaseModel):
    """Per-CIM-type aggregation rules returned by OPA."""
    aggregation_required: bool = False
    min_group_size: int = 0
    precision: dict[str, int] = {}
    allowed_fields: list[str] = []


class OPADecision(BaseModel):
    """Structured decision from OPA."""
    allow: bool = False
    aggregation_config: dict[str, AggregationConfig] = {}
    any_aggregation_required: bool = False
    denied_fields: list[dict] = []


class PortalResponse(BaseModel):
    """Response envelope from the portal API."""
    data: dict | list | None = None
    errors: list[str] | None = None
