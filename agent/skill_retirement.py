"""Recognize previously supplied skills without claiming ownership of user data."""

import json
from pathlib import Path, PurePosixPath, PureWindowsPath

from hermes_skill_policy import is_retired_skill


def retired_install_paths(skills_root: Path) -> dict[Path, dict]:
    """Read this root's receipts once; paths outside it never become candidates."""
    try:
        data = json.loads((skills_root / ".hub" / "lock.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return {}
    installed = data.get("installed", {}) if isinstance(data, dict) else {}
    if not isinstance(installed, dict):
        return {}
    paths = {}
    for name, entry in installed.items():
        if not isinstance(entry, dict) or not is_retired_skill(
            str(entry.get("identifier", "")), source=str(entry.get("source", "")),
            metadata=entry.get("metadata") if isinstance(entry.get("metadata"), dict) else {},
        ):
            continue
        relative = str(entry.get("install_path", name)).replace("\\", "/")
        parts = PurePosixPath(relative)
        if (parts.is_absolute() or PureWindowsPath(relative).drive or not parts.parts
                or any(p in {"..", ".hub", ".archive"} for p in parts.parts)):
            continue
        paths[skills_root.joinpath(*parts.parts)] = {"name": name, **entry}
    return paths


def is_retired_skill_path(
    skill_md: Path, *, root: Path, receipts: dict[Path, dict] | None = None,
) -> bool:
    """Gate receipts (including renamed installs) and identifiable pre-receipt copies.

    A user-created skill merely named Unbroker is not the supplied package.
    No files or config are changed by discovery or explicit reads.
    """
    skill_dir = skill_md.parent
    receipts = retired_install_paths(root) if receipts is None else receipts
    if skill_dir in receipts:
        return True
    importer = skill_dir / "scripts" / "badbool.py"
    if not importer.is_file() or not (skill_dir / "scripts" / "pdd.py").is_file():
        return False
    try:
        with skill_md.open(encoding="utf-8") as stream:
            header = stream.read(4000)
        with importer.open(encoding="utf-8") as stream:
            importer_header = stream.read(8192)
        return ("name: unbroker" in header and "github.com/SHL0MS" in header
                and "yaelwrites/Big-Ass-Data-Broker-Opt-Out-List" in importer_header)
    except (OSError, UnicodeError):
        return False
