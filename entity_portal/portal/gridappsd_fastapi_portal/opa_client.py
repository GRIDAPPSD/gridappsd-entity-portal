"""HTTP client for OPA policy decisions."""

import logging
from pathlib import Path

import httpx

from entity_portal.portal.gridappsd_fastapi_portal.models import AggregationConfig, OPADecision, OPAInput

_log = logging.getLogger(__name__)

# OPA policy path for our CIM authz package
POLICY_PATH = "/v1/data/cim/authz"


class OPAClient:
    def __init__(self, opa_url: str, schema_path: str | Path):
        self.opa_url = opa_url.rstrip("/")
        self.policy_url = f"{self.opa_url}{POLICY_PATH}"
        self._schema_text = Path(schema_path).read_text()
        self._client = httpx.Client(timeout=5.0)

    def check(self, entity: str, query: str) -> OPADecision:
        """Send a GraphQL query to OPA for authorization."""
        opa_input = OPAInput(entity=entity, query=query, schema_=self._schema_text)
        payload = opa_input.to_opa_payload()

        _log.debug("OPA request to %s for entity=%s", self.policy_url, entity)

        try:
            resp = self._client.post(self.policy_url, json=payload)
            resp.raise_for_status()
        except httpx.HTTPError as e:
            _log.error("OPA request failed: %s", e)
            return OPADecision(allow=False)

        result = resp.json().get("result", {})
        _log.debug("OPA result: %s", result)

        # Parse aggregation_config from OPA's structured response
        agg_config = {}
        for cim_type, config in result.get("aggregation_config", {}).items():
            agg_config[cim_type] = AggregationConfig(**config)

        return OPADecision(
            allow=result.get("allow", False),
            aggregation_config=agg_config,
            any_aggregation_required=result.get("any_aggregation_required", False),
            denied_fields=result.get("denied_fields", []),
        )

    def close(self):
        self._client.close()
