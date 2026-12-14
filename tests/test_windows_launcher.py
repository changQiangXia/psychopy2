from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


class WindowsLauncherTests(unittest.TestCase):
    def test_exactly_one_ascii_crlf_batch_file(self) -> None:
        batch_files = sorted(ROOT.glob("*.bat"))
        self.assertEqual([path.name for path in batch_files], ["start_experiment.bat"])

        content = batch_files[0].read_bytes()
        self.assertTrue(content.startswith(b"@echo off\r\n"))
        self.assertNotIn(b"\n", content.replace(b"\r\n", b""))
        self.assertTrue(all(byte < 128 for byte in content))
        self.assertIn(b"PSY_PYTHON", content)
        self.assertIn(b"psy_python.txt", content)
        self.assertIn(b"mamba run -n psy python", content)
        self.assertIn(b"grad_cpt.py", content)
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("/psy_python.txt", gitignore)
        self.assertIn("/程序的修改.docx", gitignore)


if __name__ == "__main__":
    unittest.main()
