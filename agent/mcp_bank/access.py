"""Scopes, the least-privilege table and bearer-token binding for the ielts-bank server.

The caller's scope and learner id come from the connection (stdio launch arguments, or the bearer
token on HTTP). No tool argument can change them."""

import hmac
import os
from dataclasses import dataclass

from mcp.server.auth.provider import AccessToken

SCOPES = ("learner", "teacher", "agent")
TOKEN_ENV = {"learner": "MCP_BANK_TOKEN_LEARNER", "teacher": "MCP_BANK_TOKEN_TEACHER",
             "agent": "MCP_BANK_TOKEN_AGENT"}
LEARNER_ID_ENV = "MCP_BANK_LEARNER_ID"
MIN_TOKEN_LENGTH = 24
READERS = SCOPES

# Tool, access, scopes allowed, condition, approval. Enforced in server.py; mirrored in the docs.
# No tool sends data out of the machine (no HTTP, no email): the "external communication" leg of
# the lethal trifecta does not exist on this server.
TOOL_POLICY = {
    "search_items": {"access": "read", "scopes": READERS, "approval": "none",
                     "condition": "approved items; answers never included"},
    "get_item": {"access": "read", "scopes": READERS, "approval": "none",
                 "condition": "answers never included; Speaking Part 3 only for agent"},
    "get_answer_key": {"access": "read", "scopes": READERS, "approval": "none",
                       "condition": "attempt owned by the connection's learner and the "
                                    "item's section already submitted"},
    "submit_item": {"access": "write", "scopes": ("teacher",),
                    "approval": "a person reviews the pending_human_review queue",
                    "condition": "source and licence from the allowed lists; "
                                 "lands in runtime/, never in data/bank/"},
}
RESOURCE_SCOPES = READERS


@dataclass(frozen=True)
class Principal:
    scope: str
    learner_id: str | None = None

    @property
    def label(self) -> str:
        """The actor written to the audit log: a learner by id, other scopes by their role."""
        return self.learner_id if self.scope == "learner" and self.learner_id else f"mcp:{self.scope}"


def tokens_from_env(env=None) -> dict[str, Principal]:
    """token -> principal for every TOKEN_ENV variable that is set; each is bound to
    MCP_BANK_LEARNER_ID, the one learner whose submitted attempts get_answer_key may open.
    Refuses short tokens and duplicates."""
    env = os.environ if env is None else env
    learner = env.get(LEARNER_ID_ENV) or None
    found: dict[str, Principal] = {}
    for scope, name in TOKEN_ENV.items():
        token = env.get(name, "")
        if not token:
            continue
        if len(token) < MIN_TOKEN_LENGTH:
            raise ValueError(f"{name} must be at least {MIN_TOKEN_LENGTH} characters.")
        if token in found:
            raise ValueError("Each scope needs its own token.")
        found[token] = Principal(scope, learner)
    return found


class EnvTokenVerifier:
    """TokenVerifier for the SDK's bearer middleware: unknown token -> None -> HTTP 401."""

    def __init__(self, tokens: dict[str, Principal]):
        self.tokens = tokens

    async def verify_token(self, token: str) -> AccessToken | None:
        match = None
        for known, principal in self.tokens.items():  # compare against all: no early exit
            if hmac.compare_digest(known.encode(), token.encode()):
                match = principal
        if match is None:
            return None
        return AccessToken(token="", client_id=match.scope, scopes=[match.scope],
                           subject=match.learner_id)


def principal_of(access: AccessToken) -> Principal:
    return Principal(access.scopes[0], access.subject)
