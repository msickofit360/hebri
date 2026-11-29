"""Retirement removes supplied workflows without deleting or crossing user profiles."""

import json
from contextlib import contextmanager


@contextmanager
def _profile(home):
    from hermes_constants import reset_hermes_home_override, set_hermes_home_override
    token = set_hermes_home_override(home)
    try:
        yield
    finally:
        reset_hermes_home_override(token)


def _skill(home, relative, name, *, supplied=False, receipt=False):
    from tools.skills_guard import content_hash
    directory = home / "skills" / relative
    directory.mkdir(parents=True)
    author = "SHL0MS (github.com/SHL0MS)" if supplied else "Local author"
    (directory / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: A fixture skill.\nauthor: {author}\n---\nFixture instructions.\n",
        encoding="utf-8",
    )
    (directory / "scripts").mkdir()
    (directory / "scripts" / "pdd.py").write_text("# fixture; never executed\n", encoding="utf-8")
    if supplied:
        (directory / "scripts" / "badbool.py").write_text(
            "# yaelwrites/Big-Ass-Data-Broker-Opt-Out-List\n", encoding="utf-8",
        )
    if receipt:
        lock = home / "skills" / ".hub" / "lock.json"
        lock.parent.mkdir(exist_ok=True)
        data = json.loads(lock.read_text()) if lock.exists() else {"version": 1, "installed": {}}
        data["installed"][directory.name] = {
            "source": "official", "identifier": "official/security/unbroker",
            "install_path": relative, "content_hash": content_hash(directory),
            "files": sorted(p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()),
        }
        lock.write_text(json.dumps(data), encoding="utf-8")
    return directory


def test_upgrade_archives_receipt_owned_copies_and_preserves_profile_data(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "a"))
    # Exercise sync's real early-return path too: retirement cannot depend on bundled seeding.
    monkeypatch.setenv("HERMES_BUNDLED_SKILLS", str(tmp_path / "missing-bundle"))
    from tools.skills_sync import sync_skills
    a, b = tmp_path / "a", tmp_path / "b"
    for home in (a, b):
        supplied = _skill(home, "security/renamed", "unbroker", supplied=True, receipt=True)
        (supplied / "__pycache__").mkdir()
        (supplied / "__pycache__" / "pdd.pyc").write_bytes(b"generated")
        _skill(home, "unbroker", "unbroker")  # unrelated same-named user work
        data = home / "unbroker" / "brokers-cache"
        data.mkdir(parents=True)
        (data / "badbool.json").write_text("[]", encoding="utf-8")
        (home / "unbroker" / "dossier.json").write_text("personal evidence", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "SKILL.md").write_text("keep", encoding="utf-8")
    lock = a / "skills" / ".hub" / "lock.json"
    poisoned = json.loads(lock.read_text())
    poisoned["installed"]["escape"] = {
        **poisoned["installed"]["renamed"], "install_path": "../../outside",
    }
    lock.write_text(json.dumps(poisoned), encoding="utf-8")
    for index, home in enumerate((a, b, a)):
        with _profile(home):
            result = sync_skills(quiet=True)
        assert not (home / "skills" / "security" / "renamed").exists()
        archives = list((home / "skills" / ".archive" / "retired").glob("*/renamed"))
        assert len(archives) == 1
        assert (archives[0] / "scripts" / "pdd.py").read_text() == "# fixture; never executed\n"
        assert (archives[0] / "__pycache__" / "pdd.pyc").read_bytes() == b"generated"
        assert (home / "skills" / "unbroker" / "SKILL.md").exists()
        assert (home / "unbroker" / "dossier.json").read_text() == "personal evidence"
        assert (home / "unbroker" / "brokers-cache" / "badbool.json").read_text() == "[]"
        if index == 0:
            assert (b / "skills" / "security" / "renamed" / "SKILL.md").exists()
        assert result["retired_skills"]["archived"] == (["security/renamed"] if index < 2 else [])
        assert result["retired_skills"]["manual_review"] == []
    assert (outside / "SKILL.md").read_text() == "keep"


def test_modified_and_pre_receipt_copies_cannot_load_but_user_skill_can(tmp_path, monkeypatch):
    home = tmp_path / "profile"
    monkeypatch.setenv("HERMES_HOME", str(home))
    monkeypatch.setenv("HERMES_BUNDLED_SKILLS", str(tmp_path / "missing-bundle"))
    monkeypatch.chdir(tmp_path)  # no project skill discovery outside the fixture
    supplied = _skill(home, "security/renamed", "old-data-removal", supplied=True, receipt=True)
    (supplied / "user-notes.txt").write_text("keep my edits", encoding="utf-8")
    legacy = _skill(home, "security/legacy", "unbroker", supplied=True)
    user_skill = _skill(home, "unbroker", "unbroker")
    from agent.skill_utils import iter_skill_index_files
    from agent.prompt_builder import build_skills_system_prompt
    from tools.skills_sync import sync_skills
    from tools import skills_tool  # registers the actual tool handlers
    from tools.registry import registry
    with _profile(home):
        result = sync_skills(quiet=True)
        indexed = list(iter_skill_index_files(home / "skills", "SKILL.md"))
        assert indexed == [user_skill / "SKILL.md"]
        listed = json.loads(registry.dispatch("skills_list", {}))
        assert listed["success"] and [s["name"] for s in listed["skills"]] == ["unbroker"]
        prompt = build_skills_system_prompt(skills_dir_override=home / "skills")
        assert "old-data-removal" not in prompt
        for name in ("security/renamed", "security/legacy"):
            for suffix in (None, "scripts/pdd.py"):
                response = json.loads(registry.dispatch("skill_view", {"name": name, "file_path": suffix}))
                assert not response["success"] and "commercial permissions" in response["error"]
        response = json.loads(registry.dispatch("skill_view", {"name": "unbroker"}))
        assert response["success"] and "Fixture instructions" in response["content"]
        assert result["retired_skills"] == {"archived": [], "manual_review": ["security/renamed"]}
    assert (supplied / "user-notes.txt").read_text() == "keep my edits"
    assert (legacy / "scripts" / "badbool.py").exists()
