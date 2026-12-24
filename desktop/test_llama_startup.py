import unittest
from unittest.mock import patch, Mock
from desktop.llama_server import LlamaCppServerManager as Manager


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.m = Manager(cpu_bin="llama-server.exe", gpu_bin="llama-server.exe")

    def test_win_get_cpu_argument(self):
        cmd = self.m.build_command("cpu")
        self.assertNotIn("-n-gpu-layers", cmd)
        self.assertEqual(cmd[-2:], ["-ngl", "0"])

    @patch("subprocess.run")
    def test_nvidia_vulkan_without_cuda(self, run):
        run.return_value = Mock(returncode=0, stderr="", stdout=(
            "Available devices:\n  Vulkan0: Intel Graphics\n"
            "  Vulkan2: NVIDIA GeForce RTX 3050 Laptop GPU (6144 MiB)\n"))
        self.m.detect_gpu = lambda: None
        self.m.gpu_binary_ready = lambda: False
        self.m._launch = Mock(return_value=Mock(pid=123, poll=Mock(return_value=None)))
        self.m._poll_health = Mock(return_value=True)
        self.m._offload_evidence = Mock(return_value={"offloaded_count": 33})
        self.m.start()
        cmd = self.m.build_command("gpu")
        self.assertEqual(cmd[cmd.index("-dev")+1], "Vulkan2")
        self.assertIn("99", cmd)
        self.assertNotIn("-n-gpu-layers", cmd)

    @patch("subprocess.run", side_effect=OSError("No executable"))
    def test_device_query_fails(self, run):
        self.assertIsNone(self.m._nvidia_vulkan())

    def test_stale_log_excluded(self):
        self.m._read_log = lambda _: ("offloaded 33/33 layers to GPU\n"
            "===== llama-server start =====\nno usable device")
        self.assertFalse(self.m._offload_evidence().get("offloaded_count"))

    def test_failed_gpu_probe_falls_back(self):
        self.m._nvidia_vulkan = lambda: "Vulkan1"
        self.m.detect_gpu = lambda: None
        self.m.gpu_binary_ready = lambda: False
        self.m._try_gpu = Mock(return_value=None)
        self.m._launch = Mock()
        self.m._poll_health = Mock(return_value=True)
        self.m.start()
        cmd = self.m._launch.call_args.args[0]
        self.assertNotIn("-dev", cmd)
        self.assertEqual(cmd[-2:], ["-ngl", "0"])

    def test_vulkan_single_launch_with_layer_evidence(self):
        m = self.m
        m.model = "Bonsai-8B-Q1_0.gguf"
        m.detect_gpu = lambda: None
        m._nvidia_vulkan = lambda: "Vulkan1"
        m._launch = Mock(return_value=Mock(pid=123, poll=Mock(return_value=None)))
        m._stop = Mock()
        m._poll_health = Mock(return_value=True)
        m._read_log = lambda _: "offloaded 33/33 layers to GPU"
        report = m.start()
        self.assertEqual(report["mode"], "gpu")
        self.assertEqual(report["evidence"]["offloaded_count"], 33)
        m._launch.assert_called_once()
        m._stop.assert_not_called()
        cmd = m._launch.call_args.args[0]
        self.assertEqual(cmd[cmd.index("--port")+1], "8080")
        self.assertEqual(cmd[cmd.index("-dev")+1], "Vulkan1")
        self.assertIn("bonsai-8b", cmd)

    def test_explicit_cpu_no_device_check(self):
        self.m.detect_gpu = Mock()
        self.m._nvidia_vulkan = Mock()
        self.m._launch = Mock()
        self.m._poll_health = Mock(return_value=True)
        self.assertEqual(self.m.start(prefer_gpu=False)["mode"], "cpu")
        self.m._nvidia_vulkan.assert_not_called()
        self.m.detect_gpu.assert_not_called()
