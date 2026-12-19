"""The whisper blueprint should not load faster-whisper until a transcription needs it."""
import subprocess
import sys
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1]


def test_importing_whisper_blueprint_does_not_load_faster_whisper():
    for module in ("flask_limiter", "gtts", "edge_tts", "deep_translator", "faster_whisper"):
        pytest.importorskip(module)
    code = (
        "import sys\n"
        "import blueprints.whisper as w\n"
        "assert 'faster_whisper' not in sys.modules, 'loaded at import'\n"
        "assert callable(w.get_whisper_model)\n"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=APP_DIR,
                            capture_output=True, text=True, timeout=120)
    if result.returncode != 0 and "Permission denied" in result.stderr:
        pytest.skip("whisper blueprint needs /var/temp188.com to be writable")
    assert result.returncode == 0, result.stderr
