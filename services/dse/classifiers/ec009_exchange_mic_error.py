from .registry import classifier, ClassifierResult, ClassificationContext

VALID_MICS = {"XNYS", "XNAS", "XASE", "ARCX", "BATS", "XCBO", "EDGX", "IEXG", "MEMX", "MIAX"}


@classifier(class_id=9)
def classify_exchange_mic_error(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    submitted = (event.get("exchangeMic") or "").upper()
    oms = (ctx.get_oms("exchangeMic") or "").upper()
    if submitted and submitted not in VALID_MICS:
        return ClassifierResult(
            exception_class_id=9,
            class_name="Exchange MIC Error",
            rule_citation="FINRA Rule 6830",
            field="exchangeMic",
            expected=oms or "VALID_ISO_MIC",
            actual=submitted,
            severity="HIGH",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    if submitted and oms and submitted != oms:
        return ClassifierResult(
            exception_class_id=9,
            class_name="Exchange MIC Error",
            rule_citation="FINRA Rule 6830",
            field="exchangeMic",
            expected=oms,
            actual=submitted,
            severity="HIGH",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    return None
