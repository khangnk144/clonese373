"""Start the ielts-bank server.

stdio (default): the host that spawns the process fixes the scope with --scope/--learner-id.
--http: streamable HTTP on 127.0.0.1 only; bearer tokens from the MCP_BANK_TOKEN_* variables map
to scopes, and a request without a known token is answered 401."""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from agent.config import ROOT
from agent.mcp_bank.access import LEARNER_ID_ENV, SCOPES, Principal, tokens_from_env
from agent.mcp_bank.server import build_server


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m agent.mcp_bank", description=__doc__)
    parser.add_argument("--scope", choices=SCOPES, default="learner", help="stdio only")
    parser.add_argument("--learner-id", default=None,
                        help=f"stdio only (HTTP reads {LEARNER_ID_ENV}); owner of get_answer_key attempts")
    parser.add_argument("--http", action="store_true", help="serve streamable HTTP on 127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--runtime-dir", type=Path, default=None,
                        help="audit, trace, attempt stores and the pending queue (default: runtime/)")
    options = parser.parse_args(argv)
    load_dotenv(ROOT / ".env")  # MCP_BANK_* may live in .env; real environment variables win
    if options.http:
        tokens = tokens_from_env()
        if not tokens:
            sys.exit("Set at least one MCP_BANK_TOKEN_LEARNER/TEACHER/AGENT variable (24+ chars).")
        server = build_server(runtime_dir=options.runtime_dir, tokens=tokens, port=options.port)
        server.run("streamable-http", host="127.0.0.1", port=options.port)
    else:
        server = build_server(runtime_dir=options.runtime_dir,
                              fixed=Principal(options.scope, options.learner_id))
        server.run("stdio")


if __name__ == "__main__":
    main()
