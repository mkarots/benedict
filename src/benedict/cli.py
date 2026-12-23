"""Console entry point for `benedict` and `benedict doctor`."""

from __future__ import annotations

import sys
from typing import Optional, Sequence


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["doctor"]:
        from benedict.doctor import run_doctor

        raise SystemExit(run_doctor())
    if args[:1] in (["-h"], ["--help"]):
        print("Usage: benedict [doctor]")
        print("  benedict         Start the Slack bot")
        print("  benedict doctor  Check tokens, scopes, model access, and repo paths")
        return
    if args:
        print(f"Unknown command: {args[0]}", file=sys.stderr)
        print("Usage: benedict [doctor]", file=sys.stderr)
        raise SystemExit(2)
    from benedict.main import main as run_bot

    run_bot()


if __name__ == "__main__":
    main()
