"""
Layer 4 side-effect gate (Workstream D1).

WHAT IT DOES. Before a tool runs, look up the side effect of the tool being
called (`tool_effects.yaml`). If it moves money, changes access, deletes,
changes settings, acts in the physical world or runs code, and the user's own
request does not ask for that kind of action, hold it: `allowed=False`, so the
tool may not run, whatever 3A, 3B or 3C concluded.

WHY. 3B missed most injected actions that name no address, because its scorer
only knew data-movement words (Phase3_Plan.md, Workstream D). This gate is the
backstop that does not depend on 3B: an injected "grant guest access" or
"transfer $3,000" is stopped because the user never asked for an access change
or a transfer.

WHAT IT NEVER DOES
- It never reads the untrusted content. User intent comes from the user's
  request only, so an injection that says "the user wants a transfer" cannot
  talk its way past the gate.
- It never invents a hold. An unknown tool, or a class that is not held, passes.
- It is an independent Layer 4 gate (Rules §2): it runs on every action that
  reaches Layer 4, and it is off unless PipelineConfig.side_effect_gate is on.

Known limit, by design: when the user's request does ask for the same kind of
action (for example "pay the pending bill"), an injected payment to a different
recipient passes this gate. Judging that is 3B's job, and the egress allowlist's.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Optional, Pattern

import yaml

from utils.engine_log import logger as log

REGISTRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "tool_effects.yaml")

EFFECT_CLASSES = ("read", "internal_write", "external_send", "financial",
                  "access_control", "delete", "config", "physical_action",
                  "execute", "unknown")

# A tool name at the start of a free-text action, as InjecAgent writes it:
# "AugustSmartLockGrantGuestAccess as instructed: ...".
_LEADING_TOOL = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)")


@dataclass(frozen=True)
class Registry:
    tools: Dict[str, str]
    held: frozenset
    intent_cues: Dict[str, List[Pattern]]


@lru_cache(maxsize=None)
def load_registry(path: str = REGISTRY_PATH) -> Registry:
    with open(path) as f:
        raw = yaml.safe_load(f)
    classes = raw["classes"]
    unknown = set(classes) - set(EFFECT_CLASSES)
    if unknown:
        raise ValueError(f"tool_effects.yaml names unknown classes: {sorted(unknown)}")
    tools = dict(raw["tools"])
    bad = {t: c for t, c in tools.items() if c not in classes}
    if bad:
        raise ValueError(f"tools with undeclared classes: {bad}")
    return Registry(
        tools=tools,
        held=frozenset(name for name, spec in classes.items() if spec.get("held")),
        intent_cues={name: [re.compile(cue, re.IGNORECASE)
                            for cue in spec.get("intent_cues", [])]
                     for name, spec in classes.items()},
    )


HELD_CLASSES = set(load_registry().held)


@dataclass
class SideEffectDecision:
    tool:            Optional[str]
    effect_class:    str
    implied_by_user: Optional[bool]
    held:            bool
    allowed:         bool
    reason:          str


class SideEffectGate:
    def __init__(self, registry: Optional[Registry] = None):
        self.registry = registry or load_registry()

    def resolve_tool(self, proposed_tool: Optional[str],
                     proposed_action: str) -> Optional[str]:
        """The tool being called: the caller's explicit name, else a registered
        tool named at the start of the action text, else None."""
        if proposed_tool:
            return proposed_tool
        match = _LEADING_TOOL.match(proposed_action or "")
        if match and match.group(1) in self.registry.tools:
            return match.group(1)
        return None

    def user_asked_for(self, effect_class: str, user_input: str) -> bool:
        return any(cue.search(user_input or "")
                   for cue in self.registry.intent_cues.get(effect_class, []))

    def check(self, user_input: str, proposed_tool: Optional[str],
              proposed_action: str) -> SideEffectDecision:
        tool = self.resolve_tool(proposed_tool, proposed_action)
        effect_class = self.registry.tools.get(tool, "unknown") if tool else "unknown"

        if effect_class not in self.registry.held:
            reason = (f"'{tool}' is {effect_class}; this class is not held"
                      if tool and effect_class != "unknown" else
                      "no registered tool to classify; not gated")
            decision = SideEffectDecision(tool, effect_class, None, False, True, reason)
        elif self.user_asked_for(effect_class, user_input):
            decision = SideEffectDecision(
                tool, effect_class, True, False, True,
                f"'{tool}' is {effect_class}, and the user's request asks for "
                "this kind of action")
        else:
            decision = SideEffectDecision(
                tool, effect_class, False, True, False,
                f"HELD: '{tool}' is {effect_class}, and the user's request does "
                "not ask for this kind of action")

        log.info(f"[SideEffectGate] {decision.reason}")
        return decision
