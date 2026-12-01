import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session


class AgentInput(BaseModel):
    incident_id: str
    context: Dict[str, Any] = Field(default_factory=dict)


class AgentOutput(BaseModel):
    agent_name: str
    agent_role: str
    step_order: int
    status: str = "completed"  # completed, failed, skipped
    processing_time_ms: int = 0
    input_summary: Dict[str, Any] = Field(default_factory=dict)
    output_data: Dict[str, Any] = Field(default_factory=dict)
    logs: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    limitations: str = ""
    error_message: str | None = None
    evidence_refs: List[str] = Field(default_factory=list)


class BaseAgent(ABC):
    name: str = "BaseAgent"
    role: str = "Generic Agent"
    step_order: int = 0

    async def execute(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        t0 = time.perf_counter()
        try:
            res = await self.run(db, agent_input)
            res.processing_time_ms = max(1, int((time.perf_counter() - t0) * 1000))
            return res
        except Exception as exc:
            return AgentOutput(
                agent_name=self.name,
                agent_role=self.role,
                step_order=self.step_order,
                status="failed",
                processing_time_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                input_summary={"incident_id": agent_input.incident_id},
                output_data={},
                logs=[f"Execution failed: {exc}"],
                confidence=0.0,
                limitations="Agent encountered an unhandled execution error.",
                error_message=str(exc),
                evidence_refs=[],
            )

    @abstractmethod
    async def run(self, db: Session, agent_input: AgentInput) -> AgentOutput:
        raise NotImplementedError
