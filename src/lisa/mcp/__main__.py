"""Allow ``python -m lisa.mcp`` execution."""

from .server import main

raise SystemExit(main())
