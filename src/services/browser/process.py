import os
import pathlib
import subprocess
import sys
from collections.abc import Callable

from ...core.logging import get_logger
from ...models.profile import Profile
from . import display

logger = get_logger("browser.process")


_PROJECT_ROOT = str(pathlib.Path(__file__).parents[3])


# B-02: プロキシ参照の解決フック。既定は恒等変換（ベース単体では従来動作
# と同じ）。x-pm はここに `xpmproxy:<id>` -> 実値の解決を差し込む。
def _identity_proxy(proxy: str) -> str:
    return proxy


_proxy_resolver: Callable[[str], str] = _identity_proxy


def set_proxy_resolver(resolver: Callable[[str], str]) -> None:
    """Replace the proxy-reference resolver (see ``resolve_proxy``)."""
    global _proxy_resolver
    _proxy_resolver = resolver


def resolve_proxy(proxy: str) -> str:
    """Resolve a proxy reference to the value the runner receives."""
    return _proxy_resolver(proxy)


def runner_command(profile: Profile) -> list[str]:
    """The runner for the profile's engine; both speak the same stdout protocol."""
    if profile.engine == "chrome":
        runner = ["-m", "chrome_engine.runner"]
    else:
        runner = [os.path.join(pathlib.Path(__file__).parent, "runner.py")]
    return [
        sys.executable,
        *runner,
        profile.name,
        resolve_proxy(str(profile.proxy)),
        profile.os_type,
        profile.timezone or "",
        profile.locale or "",
    ]


def spawn_browser(
    profile: Profile,
    env_overrides: dict[str, str] | None = None,
) -> subprocess.Popen:
    """Spawn the browser subprocess for the given profile.

    B-02: ``env_overrides`` applies extra environment variables to the child
    only (e.g. FOXPROFILE_HEADLESS for a background launch), leaving the
    parent process untouched.
    """
    env = os.environ.copy()
    if env_overrides:
        env.update(env_overrides)
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = _PROJECT_ROOT + (
        os.pathsep + existing_pythonpath if existing_pythonpath else ""
    )
    return subprocess.Popen(
        runner_command(profile),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=pathlib.Path.cwd(),
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )


def terminate(proc: subprocess.Popen, name: str, timeout: int = 5) -> None:
    """Gracefully terminate a browser process, force-kill on timeout."""
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        try:
            proc.wait(timeout=timeout)
            logger.info("Browser %s terminated gracefully", name)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=1)
            logger.warning("Browser %s force killed after timeout", name)
    except Exception as e:
        logger.exception("Error terminating browser %s: %s", name, e)
    finally:
        cleanup(proc)


def cleanup(proc: subprocess.Popen) -> None:
    """Stop the Xvfb of a runner that exited without stopping it (killed, crashed)."""
    if proc.poll() is not None:
        display.stop_for_runner(proc.pid)


def wait_for_exit(
    proc: subprocess.Popen,
    name: str,
    notify_stopped: Callable[[], None],
) -> None:
    """Block until the process exits, then fire the callback."""
    try:
        proc.wait()
    except Exception as e:
        logger.exception("Wait error for profile %s: %s", name, e)
    finally:
        # A runner that died on its own (crash, OOM kill) never ran its cleanup.
        cleanup(proc)
        notify_stopped()
