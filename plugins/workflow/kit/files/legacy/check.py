#!/usr/bin/env python3
"""Moved: the workflow check is now .agent-workflow/check.py.

The workflow kit moved its own files out of .claude/. This stub keeps old callers working, such as
a CI job, a hand-written hook command or a session that started before the move. It runs the new
script with the same arguments, input and working folder, and exits with its exit code.
If the new script is missing it fails, so a check never passes by accident.

Once nothing calls this path, run
`workflow-kit exclude .claude/workflow/check.py` and delete this file.
"""

import os
import subprocess
import sys

NEW = os.path.join(".agent-workflow", "check.py")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
script = os.path.join(ROOT, NEW)
if not os.path.isfile(script):
    sys.exit(f"{NEW} not found; run `workflow-kit sync --apply` to restore it.")
sys.exit(subprocess.run([sys.executable, script, *sys.argv[1:]]).returncode)
