"""Run bounded synchronous work without blocking the server event loop."""
import asyncio
from contextvars import copy_context
from functools import partial


async def run_blocking_operation(function, /, *args, **kwargs):
    """Keep ownership of a worker until it finishes, including after cancellation.

    Cancelling an executor await does not stop its thread. Drain it before
    propagating cancellation so callers do not release a project/worktree lock
    while repository mutations or subprocess cleanup are still in progress.
    """
    context = copy_context()
    operation = partial(function, *args, **kwargs)

    def invoke():
        try:
            return True, context.run(operation)
        except BaseException as error:
            # Python 3.14 logs exceptions in cancelled shielded futures even
            # when another waiter retrieves them. Carry the outcome as data so
            # cancelled workers cannot leak tracebacks through that log path.
            return False, error

    future = asyncio.get_running_loop().run_in_executor(None, invoke)
    try:
        success, outcome = await asyncio.shield(future)
    except asyncio.CancelledError:
        while not future.done():
            try:
                await asyncio.shield(future)
            except asyncio.CancelledError:
                continue
            except BaseException:
                break
        if not future.cancelled():
            future.exception()  # Retrieve any failure after cancellation.
        raise
    if success:
        return outcome
    raise outcome
