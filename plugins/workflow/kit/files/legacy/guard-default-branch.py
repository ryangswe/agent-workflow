#!/usr/bin/env python3
"""Moved: the branch guard is now .agent-workflow/hooks/guard-default-branch.py.

The workflow kit moved its own files out of .claude/. This stub keeps old callers working, such as
a CI job, a hand-written hook command or a session that started before the move. It runs the new
script with the same arguments, input and working folder, and exits with its exit code.
If the new script is missing it exits 0, as the kit's hook commands do, because exit 2 from a hook
blocks the call.

Once nothing calls this path, run
`workflow-kit exclude .claude/hooks/guard-default-branch.py` and delete this file.
"""

import os
import subprocess
import sys

NEW = os.path.join(".agent-workflow", "hooks", "guard-default-branch.py")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
script = os.path.join(ROOT, NEW)
if not os.path.isfile(script):
    sys.exit(0)
sys.exit(subprocess.run([sys.executable, script, *sys.argv[1:]]).returncode)
