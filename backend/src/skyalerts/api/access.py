"""Cloudflare Access authorizer: validate the Cf-Access-Jwt-Assertion JWT.

make_cf_access_authorizer returns an authorize(request) for create_admin_router. It raises
HTTP 401 for anything that is not a valid, unexpired token for this application.
"""

from collections.abc import Callable, Collection
from typing import Any

import jwt
from fastapi import HTTPException
from starlette.requests import Request

HEADER = "Cf-Access-Jwt-Assertion"


def _denied() -> HTTPException:
    return HTTPException(status_code=401, detail="Unauthorized")


def make_cf_access_authorizer(
    *,
    team_domain: str,
    audience: str,
    key_provider: Callable[[str], Any],
    allowed_emails: Collection[str] = frozenset(),
) -> Callable[[Request], None]:
    """key_provider(kid) returns the public key, or raises KeyError for an unknown kid.

    An empty allowed_emails means no email check (Cloudflare's own policy decides).
    """
    issuer = f"https://{team_domain}"
    allowed = frozenset(email.lower() for email in allowed_emails)

    def authorize(request: Request) -> None:
        token = request.headers.get(HEADER)
        if not token:
            raise _denied()
        try:
            kid = jwt.get_unverified_header(token).get("kid")
            if not isinstance(kid, str):
                raise _denied()
            claims = jwt.decode(
                token,
                key_provider(kid),
                algorithms=["RS256"],
                audience=audience,
                issuer=issuer,
                options={"require": ["exp", "aud", "iss"]},
            )
        except (jwt.PyJWTError, KeyError) as error:
            raise _denied() from error
        if allowed:
            email = claims.get("email")
            if not isinstance(email, str) or email.lower() not in allowed:
                raise _denied()

    return authorize
