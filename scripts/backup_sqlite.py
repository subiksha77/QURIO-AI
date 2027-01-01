from pathlib import Path
import shutil
import sys
from datetime import datetime, timezone


def main() -> int:
    source = Path(sys.argv[1] if len(sys.argv) > 1 else "qurio.db")
    destination_dir = Path(sys.argv[2] if len(sys.argv) > 2 else "backups")
    if not source.exists():
        print(f"Database not found: {source}")
        return 1
    destination_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    destination = destination_dir / f"{source.stem}-{stamp}.db"
    shutil.copy2(source, destination)
    print(destination)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
