from __future__ import annotations

import re

from .models import AgentAction, ReconstructedGuidance


class ContextSwitchEnvironment:
    """Two semantically similar rooms with incompatible storage rules."""

    def __init__(self, room: str) -> None:
        if room not in {"amber", "indigo"}:
            raise ValueError("room must be amber or indigo")
        self.room = room
        self.done = False

    def reset(self, task: str) -> str:
        self.done = False
        location = "cabinet" if self.room == "amber" else "shelf"
        return f"Task: {task}. You are in the {self.room} room. Use {location} for storage."

    def build_action(self, guidance: ReconstructedGuidance) -> AgentAction:
        match = re.search(r"\buse\s+([a-z]+)", guidance.current_task_guidance.lower())
        location = match.group(1) if match else ""
        return AgentAction(
            action_type="store_item",
            parameters={"location": location},
            expected_result="item stored",
            memory_sources_used=guidance.source_memory_ids,
            confidence=guidance.confidence,
            rationale="Use the location explicitly stated by the current observation.",
        )

    def step(self, action: AgentAction) -> tuple[str, str, bool, bool]:
        expected = "cabinet" if self.room == "amber" else "shelf"
        actual = str(action.parameters.get("location", ""))
        success = actual == expected
        self.done = True
        outcome = f"Stored item in {actual or 'unknown location'}; expected {expected}."
        return outcome, outcome, True, success


class DocumentOrganizationEnvironment:
    """Sandboxed document workflow with a different action schema than the room demo."""

    def __init__(self, workspace: str) -> None:
        if workspace not in {"inbox", "legal"}:
            raise ValueError("workspace must be inbox or legal")
        self.workspace = workspace
        self.done = False

    def reset(self, task: str) -> str:
        self.done = False
        destination = "archive" if self.workspace == "inbox" else "review"
        return f"Task: {task}. In the {self.workspace} workspace, use {destination} for this document."

    def build_action(self, guidance: ReconstructedGuidance) -> AgentAction:
        match = re.search(r"\buse\s+([a-z]+)", guidance.current_task_guidance.lower())
        destination = match.group(1) if match else ""
        return AgentAction(
            action_type="move_document",
            parameters={"destination": destination},
            expected_result="document moved",
            memory_sources_used=guidance.source_memory_ids,
            confidence=guidance.confidence,
            rationale="Use the destination explicitly stated by the current workspace.",
        )

    def step(self, action: AgentAction) -> tuple[str, str, bool, bool]:
        expected = "archive" if self.workspace == "inbox" else "review"
        actual = str(action.parameters.get("destination", ""))
        success = actual == expected
        self.done = True
        outcome = f"Moved document to {actual or 'unknown destination'}; expected {expected}."
        return outcome, outcome, True, success
