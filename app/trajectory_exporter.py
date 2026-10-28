"""Rollout Trajectory Exporter (RTE).
Thu thập, cấu trúc hóa và xuất dữ liệu quỹ đạo thực thi (Interaction Trajectories)
của AI Agents trong AISDO theo chuẩn dataset huấn luyện Reinforcement Learning của Microsoft Agent Lightning & verl.
"""
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class AgentTrajectory:
    trajectory_id: str
    project_id: str
    task_id: str
    subsystem_id: str
    agent_name: str
    action_type: str
    prompt: str
    generated_source: str
    generated_test: str
    reward_score: float
    verdict: str
    reward_components: Dict[str, Any] = field(default_factory=dict)
    penalties: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_agent_lightning_sample(self) -> Dict[str, Any]:
        """Chuẩn hóa sang mẫu dữ liệu training tương thích verl / Agent Lightning Trainer."""
        return {
            "sample_id": self.trajectory_id,
            "task_id": self.task_id,
            "subsystem": self.subsystem_id,
            "conversations": [
                {"role": "user", "content": self.prompt},
                {
                    "role": "assistant",
                    "content": json.dumps({
                        "source_code": self.generated_source,
                        "test_code": self.generated_test
                    }, ensure_ascii=False)
                }
            ],
            "reward": self.reward_score,
            "verdict": self.verdict,
            "metrics": {
                **self.reward_components,
                "penalties_count": len(self.penalties),
            },
            "timestamp": self.created_at
        }


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_WORKSPACES_DIR = os.path.join(BASE_DIR, "workspaces")


class TrajectoryExporter:
    """Quản lý và xuất dữ liệu quỹ đạo hành vi (Trajectories) của Agent."""

    def __init__(self, base_workspaces_dir: Optional[str] = None):
        self.base_dir = base_workspaces_dir or DEFAULT_WORKSPACES_DIR

    def _get_storage_dir(self, project_id: str) -> str:
        d = os.path.join(self.base_dir, project_id, "trajectories")
        os.makedirs(d, exist_ok=True)
        return d

    def _get_log_file(self, project_id: str) -> str:
        return os.path.join(self._get_storage_dir(project_id), "rollout_trajectories.jsonl")

    def record_trajectory(
        self,
        project_id: str,
        task: Dict[str, Any],
        prompt: str,
        generated_source: str,
        generated_test: str,
        reward_breakdown: Dict[str, Any],
        agent_name: str = "Alex (Senior Dev)",
    ) -> AgentTrajectory:
        """Ghi nhận một mẫu quỹ đạo hành vi kèm điểm thưởng RL sau khi hoàn thành task."""
        now_ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        tid = f"traj_{project_id}_{task.get('task_id', 'TSK')}_{now_ts}"
        
        traj = AgentTrajectory(
            trajectory_id=tid,
            project_id=project_id,
            task_id=task.get("task_id", "TSK-UNKNOWN"),
            subsystem_id=task.get("subsystem_id", "core"),
            agent_name=agent_name,
            action_type=task.get("action_type", "CREATE"),
            prompt=prompt,
            generated_source=generated_source,
            generated_test=generated_test,
            reward_score=reward_breakdown.get("total_reward", 0.0),
            verdict=reward_breakdown.get("verdict", "ACCEPTABLE"),
            reward_components=reward_breakdown.get("components", {}),
            penalties=reward_breakdown.get("penalties", []),
            metadata=task.get("metadata", {})
        )

        # Lưu append vào file JSONL
        log_path = self._get_log_file(project_id)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(traj.to_agent_lightning_sample(), ensure_ascii=False) + "\n")

        return traj

    def load_trajectories(self, project_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Đọc danh sách các mẫu quỹ đạo đã ghi nhận."""
        log_path = self._get_log_file(project_id)
        if not os.path.exists(log_path):
            return []
        items = []
        try:
            with open(log_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        items.append(json.loads(line))
        except Exception:
            pass
        return items[-limit:]

    def export_dataset_for_trainer(self, project_id: str, target_file: Optional[str] = None) -> Dict[str, Any]:
        """Xuất dataset huấn luyện chuẩn verl / Agent Lightning JSONL."""
        samples = self.load_trajectories(project_id, limit=5000)
        export_path = target_file or os.path.join(self._get_storage_dir(project_id), "agent_lightning_training_dataset.jsonl")
        
        with open(export_path, "w", encoding="utf-8") as f:
            for s in samples:
                f.write(json.dumps(s, ensure_ascii=False) + "\n")

        # Thống kê nhanh phân phối điểm thưởng
        rewards = [s.get("reward", 0.0) for s in samples]
        avg_reward = sum(rewards) / len(rewards) if rewards else 0.0
        optimal_count = sum(1 for s in samples if s.get("verdict") == "OPTIMAL")

        return {
            "project_id": project_id,
            "export_file": export_path,
            "total_samples": len(samples),
            "average_reward": round(avg_reward, 4),
            "optimal_samples": optimal_count,
            "status": "READY_FOR_TRAINER"
        }


trajectory_exporter = TrajectoryExporter()
