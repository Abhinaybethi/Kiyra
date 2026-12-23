"""Optional foreground supervisor. Start before Kiyra, stop with Ctrl+C."""
import time
from llama_server import ModelServerLauncher


def supervise(factory=ModelServerLauncher, sleep=time.sleep):
    for attempt in range(3):
        launcher = factory()
        try:
            ok, message = launcher.ensure(prefer_gpu=attempt == 0)
            print(message, flush=True)
            if ok:
                ready, reason = launcher.probe_generation(timeout=30)
                print(reason, flush=True)
                if not launcher.started_here:
                    return 0 if ready else 1
                if ready and launcher.proc is not None:
                    print("Monitoring local model. Ctrl+C to stop.", flush=True)
                    launcher.proc.wait()
                    print("Model exited unexpectedly.", flush=True)
            elif launcher.manager is None:
                return 1
        finally:
            if launcher.started_here:
                if launcher.proc is not None and launcher.proc.poll() is None:
                    launcher.stop()
            elif launcher.manager is not None:
                proc = launcher.manager.proc
                if proc is not None and proc.poll() is None:
                    launcher.manager.stop()
        if attempt < 2:
            sleep(2 ** attempt)
    return 1


if __name__ == "__main__":
    try:
        raise SystemExit(supervise())
    except KeyboardInterrupt:
        print("Stopped monitoring.")
