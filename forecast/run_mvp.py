"""MVP core CLI entry point.

MVP core = observable-trace-prefix early failure warning + cross-paradigm
transfer evaluation for CoT / ReAct / Plan-and-Execute.
"""

from __future__ import annotations

from .run_phase2 import main

if __name__ == "__main__":
    main()
