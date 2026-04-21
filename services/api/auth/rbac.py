from fastapi import HTTPException, Depends
from .jwt import get_current_user, CurrentUser

ROLE_HIERARCHY: dict[str, set[str]] = {
    "examiner":       {"read_audit"},
    "auditor":        {"read_audit", "read_wsp", "read_exceptions"},
    "analyst":        {"read_exceptions", "approve_playbook", "escalate", "read_audit"},
    "senior_analyst": {"read_exceptions", "approve_playbook", "escalate", "read_audit", "approve_all"},
    "supervisor":     {"read_exceptions", "approve_playbook", "approve_all", "override", "escalate", "read_wsp", "sign_wsp", "read_audit"},
    "cco":            {"read_exceptions", "approve_all", "read_wsp", "read_audit", "read_dashboard"},
    "admin":          {"*"},
}


def require_permission(permission: str):
    async def _check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        perms = ROLE_HIERARCHY.get(user.role, set())
        if "*" not in perms and permission not in perms:
            raise HTTPException(403, f"Role '{user.role}' lacks permission '{permission}'")
        return user
    return Depends(_check)
