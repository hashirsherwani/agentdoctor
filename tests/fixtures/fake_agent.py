from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> int:
    prompt_file = (
        Path(sys.argv[1]) if len(sys.argv) > 1 else Path(os.environ["AGENTDOCTOR_PROMPT_FILE"])
    )
    repo_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(os.environ["AGENTDOCTOR_REPO_DIR"])
    marker = repo_dir / ".agentdoctor_fake_result.txt"
    marker.write_text(prompt_file.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"wrote {marker.relative_to(repo_dir).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
