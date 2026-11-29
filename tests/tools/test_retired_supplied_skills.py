"""Retired bundled data cannot return through cached discovery or installation."""

from dataclasses import replace

import pytest


SKILL_MD = "---\nname: unbroker\ndescription: Test independent skill.\n---\nUser-owned instructions.\n"


def test_supplied_unbroker_is_filtered_before_any_upstream_download(tmp_path, monkeypatch):
    from tools.skills_hub_github import GitHubAuth, GitHubSource
    from tools.skills_hub_official import HermesIndexSource, OptionalSkillSource

    def unexpected_network(*args, **kwargs):
        pytest.fail("retired skill reached the upstream download path")

    monkeypatch.setattr(GitHubSource, "_get_repo_tree", unexpected_network)
    monkeypatch.setattr(GitHubSource, "_fetch_file_content", unexpected_network)
    optional = OptionalSkillSource()
    optional._optional_dir = tmp_path / "optional-skills"
    for name in ("unbroker", "other-skill"):
        directory = optional._optional_dir / "security" / name
        directory.mkdir(parents=True)
        (directory / "SKILL.md").write_text(SKILL_MD.replace("unbroker", name), encoding="utf-8")
    # Old in-memory/disk indexes must not make a removed bundled entry installable.
    optional._remote_dirs = {"security/unbroker": True, "security/other-skill": True}
    assert [skill.name for skill in optional.list_local()] == ["other-skill"]
    assert [skill.name for skill in optional.search("")] == ["other-skill"]
    assert optional.fetch("official/security/other-skill") is not None
    for identifier in ("official/security/unbroker", "official/unbroker", "security/unbroker", "unbroker"):
        assert optional.fetch(identifier) is None
        assert optional.inspect(identifier) is None
    # Removal of the on-disk directory must not activate the live-repo fallback.
    optional._optional_dir = tmp_path / "empty"
    assert optional.fetch("official/security/unbroker") is None

    github = GitHubSource(GitHubAuth())
    for repo in ("NousResearch/hermes-agent", "SYNAPSEK-LABS/hebri", "msickofit360/hebri"):
        identifier = f"{repo}/optional-skills/security/unbroker"
        assert github.fetch(identifier) is None
        assert github.inspect(identifier) is None

    independent = {"name": "unbroker", "identifier": "example/independent/unbroker",
                   "source": "github", "repo": "example/independent", "path": "unbroker"}
    index = HermesIndexSource(GitHubAuth())
    index._loaded = True
    index._index = {"skills": [
        {"name": "unbroker", "identifier": "official/security/unbroker", "source": "official"},
        {"name": "old-alias", "identifier": "old-alias", "source": "github",
         "resolved_github_id": "NousResearch/hermes-agent/optional-skills/security/unbroker"},
        independent,
    ]}
    assert [skill.identifier for skill in index.search("")] == [independent["identifier"]]
    assert index.fetch("old-alias") is None
    assert index.fetch("official/security/unbroker") is None
    assert index.inspect(independent["identifier"]) is not None


def test_cached_retired_bundles_cannot_install_or_update_but_independent_skills_can(tmp_path):
    from hermes_constants import reset_hermes_home_override, set_hermes_home_override
    from tools.skills_guard import ScanResult
    from tools.skills_hub import HubLockFile
    from tools.skills_hub_install import (
        check_for_skill_updates, install_from_quarantine, quarantine_bundle,
    )
    from tools.skills_hub_models import SkillBundle

    retired = SkillBundle("renamed-copy", {"SKILL.md": SKILL_MD}, "official",
                          "official/security/unbroker", "builtin")
    result = ScanResult("renamed-copy", "official", "builtin", "safe")
    for profile in ("a", "b", "a"):
        home = tmp_path / profile
        token = set_hermes_home_override(home)
        try:
            old = home / "skills" / "renamed-copy"
            old.mkdir(parents=True, exist_ok=True)
            personal = old / "user-note.txt"
            personal.write_text("keep this", encoding="utf-8")
            stale = home / "skills" / ".hub" / "quarantine" / "renamed-copy"
            stale.mkdir(parents=True, exist_ok=True)
            (stale / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
            for bundle in (
                retired,
                replace(retired, source="hermes-index", identifier="cached-alias", metadata={
                    "source_url": "https://github.com/NousResearch/hermes-agent/tree/main/"
                                  "optional-skills/security/unbroker",
                }),
            ):
                with pytest.raises(ValueError, match="commercial permissions"):
                    quarantine_bundle(bundle)
                with pytest.raises(ValueError, match="commercial permissions"):
                    install_from_quarantine(stale, "renamed-copy", "", bundle, result)
            assert personal.read_text(encoding="utf-8") == "keep this"
            assert (stale / "SKILL.md").exists()
            lock = HubLockFile()
            lock.record_install("renamed-copy", "official", retired.identifier, "builtin", "safe",
                                "old-hash", "renamed-copy", ["SKILL.md"])
            rows = check_for_skill_updates("renamed-copy", lock=lock, sources=[])
            assert rows[0]["status"] == "unavailable"

            independent = SkillBundle("unbroker", {"SKILL.md": SKILL_MD}, "github",
                                      "example/independent/unbroker", "community")
            quarantined = quarantine_bundle(independent)
            installed = install_from_quarantine(quarantined, "unbroker", "", independent, result)
            assert (installed / "SKILL.md").read_text(encoding="utf-8") == SKILL_MD
        finally:
            reset_hermes_home_override(token)
