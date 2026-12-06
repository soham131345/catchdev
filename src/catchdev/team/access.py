"""Enterprise extension contracts. These are not claims of SAML or SCIM certification."""
from typing import Protocol
class IdentityProvider(Protocol):
    def authenticate(self,bearer_token: str) -> dict: ...
class RoleAuthorizer(Protocol):
    def allowed(self,identity: dict,role: str) -> bool: ...
ROLES={"viewer":0,"developer":1,"approver":2,"policy_admin":3,"system_admin":4}
def role_allowed(identity: dict,required: str) -> bool:
    roles=identity.get("roles",[])
    return any(r in ROLES and ROLES[r]>=ROLES[required] for r in roles)
ENTERPRISE_CONTRACTS={"saml":"Future hosted IdP metadata and ACS contract; not shipped","scim":"Future hosted user lifecycle contract; not shipped","rbac":"viewer, developer, approver, policy_admin, system_admin"}
