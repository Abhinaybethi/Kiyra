"""Offline startup tests. No running server or GPU required."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

if __package__:
    from . import llama_server as server
else:
    import llama_server as server


class NvidiaStartupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = Path(self.tmp.name) / "server.log"
        self.model = "Bonsai-8B-Q1_0.gguf"
        self.manager = m = server.LlamaCppServerManager(
            model=self.model, cpu_bin="llama-server.exe", gpu_bin="llama-server.exe",
            host="127.0.0.1", port=8080, log_path=str(self.log))
        self.child = Mock(pid=42)
        self.child.poll.return_value = None
        def launch(cmd):
            m.proc = self.child
            return self.child
        m._launch = Mock(side_effect=launch)
        m._poll_health = Mock(return_value=True)
        m.detect_gpu = Mock(return_value=None)
        m._stop = Mock()

    def test_win_get(self):
        binary = Path(self.tmp.name) / "Microsoft/WinGet/Packages/ggml.llamacpp_abc/llama-server.exe"
        binary.parent.mkdir(parents=True)
        binary.touch()
        with patch.dict(server.os.environ, LOCALAPPDATA=self.tmp.name):
            self.assertEqual(server._installed_server(), str(binary))

    def devices(self, output):
        return patch.object(server.subprocess, "run", return_value=SimpleNamespace(
            stdout=output, stderr="", returncode=0))

    def test_quiet_vulkan_uses_real_port_once(self):
        with self.devices("Vulkan0: Intel UHD\n  Vulkan1: NVIDIA GeForce RTX 3050"):
            report = self.manager.start()
        self.assertEqual(report["mode"], "vulkan-requested")
        self.manager._launch.assert_called_once_with([
            "llama-server.exe", "-m", self.model, "--port", "8080", "--host",
            "127.0.0.1", "-ngl", "99", "-dev", "Vulkan1", "-c", "4096",
            "--alias", "bonsai-8b"])
        self.manager._stop.assert_not_called()
        self.manager.detect_gpu.assert_not_called()

    def test_reordered_devices(self):
        self.log.write_text("offloaded 33/33 layers to GPU")
        with self.devices("Vulkan0: NVIDIA RTX 3050\nVulkan1: Intel"):
            report = self.manager.start()
        self.assertEqual(report["mode"], "gpu")
        self.assertEqual(report["evidence"]["device"], "Vulkan0")

    def test_failed_gpu_reaped_before_cpu(self):
        self.manager._poll_health.side_effect = [False, True]
        with self.devices("Vulkan1: NVIDIA RTX"):
            report = self.manager.start()
        self.manager._stop.assert_called_once_with(self.child)
        self.assertEqual(report["mode"], "cpu")
        self.assertEqual(report["command"][-2:], ["-ngl", "0"])

    def test_explicit_zero_is_not_success(self):
        self.log.write_text("offloaded 0/33 layers to GPU")
        with self.devices("Vulkan1: NVIDIA RTX"):
            self.assertEqual(self.manager.start()["mode"], "cpu")

    def test_cpu_override(self):
        with patch.object(self.manager, "_nvidia_vulkan") as probe:
            self.assertEqual(self.manager.start(prefer_gpu=False)["mode"], "cpu")
            probe.assert_not_called()

    def test_reuse_foreign_server(self):
        factory = Mock()
        launcher = server.ModelServerLauncher(manager_factory=factory)
        launcher.is_running = Mock(return_value=True)
        self.assertTrue(launcher.ensure()[0])
        self.assertFalse(launcher.started_here)
        factory.assert_not_called()
