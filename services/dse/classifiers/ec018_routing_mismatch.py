from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=18)
def classify_routing_mismatch(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    route_id = event.get("routeId")
    exchange_mic = event.get("exchangeMic")
    oms_route_dest = ctx.get_oms("routeDestination")
    if not route_id or not exchange_mic or not oms_route_dest:
        return None
    if exchange_mic != oms_route_dest:
        return ClassifierResult(
            exception_class_id=18,
            class_name="Routing Mismatch",
            rule_citation="FINRA Rule 6830",
            field="routeId",
            expected=oms_route_dest,
            actual=exchange_mic,
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
