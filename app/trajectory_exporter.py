"""Rollout Trajectory Exporter (RTE).
Thu thập, cấu trúc hóa và xuất dữ liệu quỹ đạo thực thi (Interaction Trajectories)
của AI Agents trong AISDO theo chuẩn dataset huấn luyện Reinforcement Learning của Microsoft Agent Lightning & verl.
"""
import json
import math
import os
import stat
import threading
from collections import deque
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
MAX_TRAJECTORY_LINE_BYTES = 10_000_000
MAX_TRAJECTORY_LOG_BYTES = 250_000_000
MAX_TRAJECTORY_READ_BYTES = 25_000_000
MAX_TRAJECTORY_ITEMS = 5_000
_TRAJECTORY_WRITE_LOCK = threading.Lock()


class TrajectoryExporter:
    """Quản lý và xuất dữ liệu quỹ đạo hành vi (Trajectories) của Agent."""

    def __init__(self, base_workspaces_dir: Optional[str] = None):
        self.base_dir = base_workspaces_dir or DEFAULT_WORKSPACES_DIR

    def _get_storage_dir(self, project_id: str) -> str:
        if (not isinstance(project_id, str) or not project_id
                or any(not (char.isalnum() or char in "_-") for char in project_id)):
            raise ValueError("Invalid project ID")
        base_dir = os.path.abspath(self.base_dir)
        if os.path.islink(base_dir) or os.path.realpath(base_dir) != base_dir:
            raise ValueError("Trajectory storage root must not be a symlink")
        if not os.path.isdir(base_dir):
            os.makedirs(base_dir, mode=0o700, exist_ok=True)
        project_dir = os.path.join(base_dir, project_id)
        if os.path.islink(project_dir) or os.path.commonpath((base_dir, os.path.realpath(project_dir))) != base_dir:
            raise ValueError("Project path must stay inside the workspace root")
        d = os.path.join(project_dir, "trajectories")
        if os.path.islink(d) or os.path.commonpath((project_dir, os.path.realpath(d))) != project_dir:
            raise ValueError("Trajectory path must stay inside the project workspace")
        from app.real_runner import real_runner
        real_runner._ensure_workspace_directory(base_dir, project_id)
        real_runner._ensure_workspace_directory(base_dir, os.path.join(project_id, "trajectories"))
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
        line = (json.dumps(traj.to_agent_lightning_sample(), ensure_ascii=False) + "\n").encode("utf-8")
        if len(line) > MAX_TRAJECTORY_LINE_BYTES:
            raise ValueError("Trajectory sample exceeds the per-record size limit")
        if os.path.islink(log_path) or (os.path.exists(log_path) and not os.path.isfile(log_path)):
            raise ValueError("Trajectory log must be a regular file")
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        from app.real_runner import real_runner
        base_dir = os.path.abspath(self.base_dir)
        relative_log = os.path.join(project_id, "trajectories", "rollout_trajectories.jsonl")
        with _TRAJECTORY_WRITE_LOCK:
            parent_fd, leaf = real_runner._open_workspace_parent_fd(
                base_dir, relative_log, create_parents=True
            )
            try:
                if parent_fd is None:
                    fd = os.open(log_path, flags, 0o600)
                else:
                    fd = os.open(leaf, flags, 0o600, dir_fd=parent_fd)
                file_stat = os.fstat(fd)
                if not stat.S_ISREG(file_stat.st_mode) or file_stat.st_nlink > 1:
                    os.close(fd)
                    raise ValueError("Trajectory log must be an unlinked regular file")
                if file_stat.st_size + len(line) > MAX_TRAJECTORY_LOG_BYTES:
                    os.close(fd)
                    raise ValueError("Trajectory log reached its storage limit")
                with os.fdopen(fd, "ab") as f:
                    f.write(line)
            finally:
                if parent_fd is not None:
                    os.close(parent_fd)

        return traj

    def load_trajectories(self, project_id: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Đọc danh sách các mẫu quỹ đạo đã ghi nhận."""
        limit = max(1, min(int(limit), MAX_TRAJECTORY_ITEMS))
        log_path = self._get_log_file(project_id)
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            from app.real_runner import real_runner
            base_dir = os.path.abspath(self.base_dir)
            relative_log = os.path.join(project_id, "trajectories", "rollout_trajectories.jsonl")
            parent_fd, leaf = real_runner._open_workspace_parent_fd(base_dir, relative_log)
            if parent_fd is None:
                fd = os.open(log_path, flags)
            else:
                try:
                    fd = os.open(leaf, flags, dir_fd=parent_fd)
                finally:
                    os.close(parent_fd)
            with os.fdopen(fd, "rb") as f:
                file_stat = os.fstat(f.fileno())
                if (not stat.S_ISREG(file_stat.st_mode)
                        or file_stat.st_nlink > 1
                        or file_stat.st_size > MAX_TRAJECTORY_LOG_BYTES):
                    return []
                offset = max(0, file_stat.st_size - MAX_TRAJECTORY_READ_BYTES)
                f.seek(offset)
                raw = f.read(MAX_TRAJECTORY_READ_BYTES + 1)
            if len(raw) > MAX_TRAJECTORY_READ_BYTES:
                return []
            if offset:
                _, separator, raw = raw.partition(b"\n")
                if not separator:
                    return []
            items = deque(maxlen=limit)
            for line in raw.splitlines():
                if not line or len(line) > MAX_TRAJECTORY_LINE_BYTES:
                    continue
                try:
                    sample = json.loads(line.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    continue
                if not isinstance(sample, dict):
                    continue
                conversations = sample.get("conversations")
                if (not isinstance(conversations, list) or len(conversations) < 2
                        or any(not isinstance(item, dict) or not isinstance(item.get("content"), str)
                               for item in conversations[:2])):
                    continue
                if not isinstance(sample.get("sample_id"), str) or not isinstance(sample.get("task_id"), str):
                    continue
                if len(sample["sample_id"]) > 256 or len(sample["task_id"]) > 256:
                    continue
                reward = sample.get("reward", 0.0)
                if isinstance(reward, bool) or not isinstance(reward, (int, float)) or not math.isfinite(reward):
                    sample["reward"] = 0.0
                if not isinstance(sample.get("verdict"), str):
                    sample["verdict"] = "UNKNOWN"
                items.append(sample)
        except Exception:
            return []
        return list(items)

    def export_dataset_for_trainer(self, project_id: str, target_file: Optional[str] = None) -> Dict[str, Any]:
        """Xuất dataset huấn luyện chuẩn verl / Agent Lightning JSONL."""
        samples = self.load_trajectories(project_id, limit=5000)
        export_path = target_file or os.path.join(self._get_storage_dir(project_id), "agent_lightning_training_dataset.jsonl")
        project_root = os.path.realpath(self._get_storage_dir(project_id))
        export_path = os.path.abspath(export_path)
        try:
            if os.path.commonpath((project_root, os.path.realpath(export_path))) != project_root:
                raise ValueError("Trajectory export must stay inside the project trajectory directory")
        except ValueError as exc:
            raise ValueError("Trajectory export must stay inside the project trajectory directory") from exc
        if os.path.islink(export_path):
            raise ValueError("Trajectory export path must not be a symlink")
        relative_export_path = os.path.relpath(export_path, project_root)
        content = "".join(json.dumps(sample, ensure_ascii=False) + "\n" for sample in samples).encode("utf-8")
        from app.real_runner import real_runner
        real_runner._atomic_write_workspace_bytes_safely(
            project_root, relative_export_path, content, max_bytes=MAX_TRAJECTORY_LOG_BYTES
        )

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
