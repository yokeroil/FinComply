from .registry import classifier, ClassifierResult, ClassificationContext

VALID_ACCOUNT_TYPES = {"CUSTOMER", "PROPRIETARY", "MARKET_MAKER", "EMPLOYEE"}


@classifier(class_id=7)
def classify_account_type_error(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    submitted = (event.get("accountType") or "").upper()
    oms = (ctx.get_oms("accountType") or "").upper()
    if submitted and submitted not in VALID_ACCOUNT_TYPES:
        return ClassifierResult(
            exception_class_id=7,
            class_name="Account Type Error",
            rule_citation="FINRA Rule 6830",
            field="accountType",
            expected=oms or "VALID_ACCOUNT_TYPE",
            actual=submitted,
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    if submitted and oms and submitted != oms:
        return ClassifierResult(
            exception_class_id=7,
            class_name="Account Type Error",
            rule_citation="FINRA Rule 6830",
            field="accountType",
            expected=oms,
            actual=submitted,
            severity="MEDIUM",
            authorization_tier="PLAYBOOK_ELIGIBLE",
        )
    return None
