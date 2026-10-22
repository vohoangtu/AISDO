from typing import Dict, Any

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3):
        self.threshold = failure_threshold
        self.counters: Dict[str, int] = {}
        self.tripped: Dict[str, bool] = {}

    def record_failure(self, project_id: str) -> bool:
        """Records a retry failure. Returns True if tripped, False otherwise."""
        count = self.counters.get(project_id, 0) + 1
        self.counters[project_id] = count
        if count >= self.threshold:
            self.tripped[project_id] = True
            return True
        return False

    def record_success(self, project_id: str):
        """Resets the failure counter upon success."""
        self.counters[project_id] = 0
        self.tripped[project_id] = False

    def is_tripped(self, project_id: str) -> bool:
        return self.tripped.get(project_id, False)

    def get_state(self, project_id: str) -> Dict[str, Any]:
        return {
            "project_id": project_id,
            "failure_count": self.counters.get(project_id, 0),
            "threshold": self.threshold,
            "is_tripped": self.tripped.get(project_id, False)
        }

    def manual_reset(self, project_id: str):
        self.counters[project_id] = 0
        self.tripped[project_id] = False

circuit_breaker = CircuitBreaker()
