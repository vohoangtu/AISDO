"""Request-scoped privacy policy for project data sent to compute engines."""
from contextvars import ContextVar

# AISDO stores prompts and training data here, outside the deliverable source.
PRIVATE_WORKSPACE_METADATA_DIRS = frozenset({"trajectories", "checkpoints"})


_PROJECT_PRIVACY_MODE: ContextVar[tuple[bool, str]] = ContextVar(
    "aisdo_project_privacy_mode", default=(False, "")
)


def project_privacy_mode_enabled() -> bool:
    enabled, project_id = _PROJECT_PRIVACY_MODE.get()
    if enabled or not project_id:
        return enabled
    # Contexts are copied into async tasks. Re-read the durable policy at every
    # provider boundary so a long-running task observes a later privacy change.
    try:
        from app.storage import project_storage
        return project_storage.get_project_privacy_mode(project_id) is not False
    except Exception:
        return True


def set_project_privacy_mode(enabled: bool, project_id: str = ""):
    """Set the current async request's policy and return its reset token."""
    return _PROJECT_PRIVACY_MODE.set((bool(enabled), project_id))


def reset_project_privacy_mode(token) -> None:
    _PROJECT_PRIVACY_MODE.reset(token)
