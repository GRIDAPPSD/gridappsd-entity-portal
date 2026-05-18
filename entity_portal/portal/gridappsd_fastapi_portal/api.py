"""FastAPI application for the EntityPortalAgent.

Exposes a GraphQL endpoint that external users query. The endpoint:
1. Receives GraphQL query string
2. Sends it to OPA for field-level authorization
3. Resolves authorized fields against the in-memory cimgraph model
4. Applies aggregation/privacy transforms per OPA decision
5. Returns JSON response
"""

import logging


from entity_portal.core import RegistrationRequest, RegistrationResult

_log = logging.getLogger(__name__)


def create_app(agent) -> FastAPI:
    """Create FastAPI app bound to a specific EntityPortalAgent instance."""
    app = FastAPI(
        title=f"CIM Data Portal — {agent.entity_id}",
        description="ABAC-protected access to CIM electrical grid data",
    )

    @app.get("/health")
    def health():
        has_graph = agent.feeder_area is not None and agent.feeder_area.graph is not None
        return {
            "status": "ok",
            "entity_id": agent.entity_id,
            "graph_loaded": has_graph,
        }

    @app.get("/register")
    def register(request: RegistrationRequest):
        return {
            "status": "ok",
            "message":agent.register(request),
        }

    @app.get("/negotiate")
    def negotiate():
        return {
            "status": "ok",
            "message":agent.register(),
        }

    @app.post("/graphql")
    def graphql_query(request: GraphQLRequest):
        """Process a GraphQL query with ABAC authorization."""

        # 1. Check authorization via OPA
        decision = agent.opa_client.check(
            entity=agent.entity_id,
            query=request.query,
        )

        if not decision.allow:
            denied = decision.denied_fields
            msg = "Query denied by access policy"
            if denied:
                field_names = [f"{d['type']}.{d['field']}" for d in denied]
                msg += f": unauthorized fields {field_names}"
            raise HTTPException(status_code=403, detail=msg)

        # 2. Resolve data from cimgraph
        try:
            result = _resolve_and_aggregate(agent, decision, request.query)
        except InsufficientDataError as e:
            raise HTTPException(status_code=403, detail=str(e))
        except Exception as e:
            _log.exception("Error resolving query")
            raise HTTPException(status_code=500, detail=f"Internal error: {e}")

        return JSONResponse(content=PortalResponse(data=result).model_dump())

    return app


def _resolve_and_aggregate(agent, decision, query: str) -> dict:
    """Resolve cimgraph data and apply aggregation per OPA decision."""
    from .resolver import resolve_class, resolve_related

    result = {}

    # Check if this is a capacitySummary query
    is_summary = "capacitySummary" in query

    # Resolve PowerElectronicsConnection
    pec_config = decision.aggregation_config.get("PowerElectronicsConnection")
    if pec_config:
        pec_data = resolve_class(
            graph=agent.feeder_area.graph,
            cim_module=agent.cim,
            cim_class_name="PowerElectronicsConnection",
            fields=pec_config.allowed_fields,
        )

        # Resolve PowerElectronicsUnit children if permitted
        peu_config = decision.aggregation_config.get("PowerElectronicsUnit")
        peu_data = {}
        if peu_config:
            peu_data = resolve_related(
                graph=agent.feeder_area.graph,
                cim_module=agent.cim,
                parent_class_name="PowerElectronicsConnection",
                relation_attr="PowerElectronicsConnection",
                child_class_name="PowerElectronicsUnit",
                child_fields=peu_config.allowed_fields,
            )

        if is_summary or (pec_config.aggregation_required and not is_summary):
            # Return aggregated summary
            pec_agg = aggregate_results(pec_data, pec_config)
            result["capacitySummary"] = pec_agg

            if peu_config and peu_data:
                peu_agg = aggregate_nested(pec_data, peu_data, peu_config)
                result["capacitySummary"].update(peu_agg)
        else:
            # Return individual records (for entities with aggregation_required=false)
            connections = []
            for mrid, record in pec_data.items():
                entry = {"mRID": mrid, **record}
                if peu_data.get(mrid):
                    entry["powerElectronicsUnits"] = peu_data[mrid]
                connections.append(entry)
            result["powerElectronicsConnections"] = connections

    return result