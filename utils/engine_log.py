"""
One logger for the engine's request-path output.

WHY THIS EXISTS (Phase 2, D§5.3). The engine was a CLI, so it said everything
with `print()`. The backend imports the same engine into a service, where a
library must not write to stdout. Before this module the only way to silence it
was to patch the code, which is exactly the kind of change that can move a
measured result.

WHY IT WRITES TO `sys.stdout` AT EMIT TIME, NOT AT IMPORT TIME. Two existing
callers capture the engine's output by swapping `sys.stdout`:

  - `evaluation/refusal_audit.py` parses the `[3B] masked ...` lines out of a
    captured run log;
  - `evaluation/probe_diagnostic.py` wraps the probe in `redirect_stdout`.

A handler bound to the process's original stdout at import time would write
past `redirect_stdout` and those callers would silently see nothing. Resolving
`sys.stdout` inside `emit` keeps `print`'s semantics exactly, including under
pytest's `capsys`.

The message text must never change here: `Handler.format` returns the record's
message verbatim because the formatter is `%(message)s`, and every call site
passes an already-interpolated string.
"""

import logging
import sys


class CurrentStdoutHandler(logging.Handler):
    """A handler that resolves `sys.stdout` for every record it emits."""

    terminator = "\n"

    def emit(self, record):
        try:
            message = self.format(record)
            sys.stdout.write(message + self.terminator)
            self.flush()
        except Exception:
            self.handleError(record)


logger = logging.getLogger("adaptishield.engine")
logger.setLevel(logging.INFO)
# The engine owns its destination. Propagating to the root logger would let a
# backend's or pytest's handler print the same line a second time.
logger.propagate = False

_stdout_handler = CurrentStdoutHandler()
_stdout_handler.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(_stdout_handler)


def quiet_stdout() -> None:
    """
    Stop the engine writing to stdout. The backend calls this at startup.

    The logger object stays alive (and `propagate=False` stays set) so nothing
    falls through to a root handler instead; the records are simply dropped.
    """
    if _stdout_handler in logger.handlers:
        logger.removeHandler(_stdout_handler)
