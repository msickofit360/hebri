"""Retirement of the supplied Unbroker dataset, independent of skill transport."""

from posixpath import normpath
from urllib.parse import unquote, urlsplit


RETIRED_SKILL_MESSAGE = (
    "The supplied Unbroker skill is unavailable in this Hebri distribution while "
    "its broker dataset's commercial permissions are unresolved."
)

_UNBROKER_REPOS = frozenset((
    "nousresearch/hermes-agent", "synapsek-labs/hebri", "msickofit360/hebri",
))
_UNBROKER_PATH = "optional-skills/security/unbroker"


def _retired_github_path(repo: str, path: str) -> bool:
    normalized = normpath(unquote(path).replace("\\", "/").strip("/")).lower()
    return repo.strip("/").lower() in _UNBROKER_REPOS and (
        normalized == _UNBROKER_PATH or normalized.startswith(_UNBROKER_PATH + "/")
    )


def _retired_identifier(identifier: str, source: str = "") -> bool:
    value = unquote(identifier).replace("\\", "/").strip().strip("/")
    lower = value.lower()
    if source.lower() == "official" or lower.startswith("official/"):
        return normpath(lower).rsplit("/", 1)[-1] == "unbroker"
    if lower.startswith(("https://", "http://")):
        url = urlsplit(value)
        if url.hostname not in {"github.com", "raw.githubusercontent.com"}:
            return False
        parts = url.path.strip("/").split("/")
        if len(parts) < 3:
            return False
        repo = "/".join(parts[:2])
        # GitHub tree/blob refs can themselves contain slashes; anchor to the
        # retired repository-relative path, not to an assumed ref length.
        tail = "/".join(parts[2:])
        marker = tail.lower().find(_UNBROKER_PATH)
        return marker >= 0 and (marker == 0 or tail[marker - 1] == "/") and (
            _retired_github_path(repo, tail[marker:])
        )
    if lower.startswith("github/"):
        value = value.split("/", 1)[1]
    parts = value.split("/", 2)
    return len(parts) == 3 and _retired_github_path("/".join(parts[:2]), parts[2])


def is_retired_skill(
    identifier: str = "", *, source: str = "", repo: str = "", path: str = "",
    metadata: dict | None = None,
) -> bool:
    """Match supplied Unbroker provenance; unrelated same-named skills stay usable."""
    if _retired_identifier(identifier, source) or _retired_github_path(repo, path):
        return True
    metadata = metadata or {}
    return _retired_github_path(
        str(metadata.get("upstream_repo", "")), str(metadata.get("upstream_path", "")),
    ) or _retired_identifier(str(metadata.get("source_url", "")))
