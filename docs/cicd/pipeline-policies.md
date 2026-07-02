# Pipeline policies
Default policy (backend/app/services.py): block on critical/high findings and exposed secrets; block production if image unscanned, scanner in error state, pipeline not passed, or coverage below threshold; production requires approved release by a different user.
Exceptions: security_policies/policy_exceptions with justification, approver and expiry; an exception never disables scanning itself.
