from .registry import classifier, ClassifierResult, ClassificationContext


@classifier(class_id=5)
def classify_symbol_error(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    symbol = event.get("symbol", "")
    oms_symbol = ctx.get_oms("symbol", symbol)
    if symbol and symbol not in ctx.security_master_symbols:
        return ClassifierResult(
            exception_class_id=5,
            class_name="Symbol Error",
            rule_citation="FINRA Rule 6830",
            field="symbol",
            expected=oms_symbol or "VALID_SYMBOL",
            actual=symbol,
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    if symbol and oms_symbol and symbol != oms_symbol:
        return ClassifierResult(
            exception_class_id=5,
            class_name="Symbol Error",
            rule_citation="FINRA Rule 6830",
            field="symbol",
            expected=oms_symbol,
            actual=symbol,
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
