"""Environment settings for Cloudflare Access.

SKYALERTS_CF_TEAM_DOMAIN  e.g. myteam.cloudflareaccess.com
SKYALERTS_CF_AUD          the Access application's AUD tag
SKYALERTS_ADMIN_EMAILS    optional, comma-separated allow-list

Neither team nor aud set means the admin API is disabled (None). Only one set is an error.
"""

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass

from skyalerts.api.env import ApiConfigError

TEAM_VAR = "SKYALERTS_CF_TEAM_DOMAIN"
AUD_VAR = "SKYALERTS_CF_AUD"
EMAILS_VAR = "SKYALERTS_ADMIN_EMAILS"

_HOSTNAME = re.compile(r"^[A-Za-z0-9.-]+$")


@dataclass(frozen=True)
class AccessSettings:
    team_domain: str
    audience: str
    allowed_emails: frozenset[str]


def load_access_settings(env: Mapping[str, str] | None = None) -> AccessSettings | None:
    env = os.environ if env is None else env
    team = env.get(TEAM_VAR, "").strip()
    audience = env.get(AUD_VAR, "").strip()
    if not team and not audience:
        return None
    if not team or not audience:
        raise ApiConfigError(f"{TEAM_VAR} and {AUD_VAR} must be set together")
    if not _HOSTNAME.match(team):
        raise ApiConfigError(f"{TEAM_VAR} must be a bare hostname, got {team!r}")
    emails = frozenset(part.strip() for part in env.get(EMAILS_VAR, "").split(",") if part.strip())
    return AccessSettings(team, audience, emails)
