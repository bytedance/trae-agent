# Copyright (c) 2025 ByteDance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

from pathlib import Path

from trae_agent.tools.ckg import ckg_database as ckg


def test_equal_snapshots_keep_codebase_paths_separate(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    monkeypatch.setattr(ckg, "CKG_DATABASE_PATH", cache)
    monkeypatch.setattr(ckg, "CKG_STORAGE_INFO_FILE", cache / "storage_info.json")
    monkeypatch.setattr(ckg, "get_folder_snapshot_hash", lambda path: "git-clean-same-commit")
    roots = [tmp_path / "lesson-a", tmp_path / "lesson-b"]
    for root in roots:
        root.mkdir()
        (root / "lesson.py").write_text("def build_lesson(): return 1\n", encoding="utf-8")

    database_paths = []
    for root in roots + roots:
        database = ckg.CKGDatabase(root)
        try:
            entries = database.query_function("build_lesson")
            assert [entry.file_path for entry in entries] == [(root / "lesson.py").as_posix()]
            database_paths.append(
                database._db_connection.execute("PRAGMA database_list").fetchone()[2]
            )
        finally:
            del database

    assert database_paths[0] != database_paths[1]
    assert database_paths[:2] == database_paths[2:]


def test_rebuilding_one_codebase_keeps_other_codebase_cache(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    monkeypatch.setattr(ckg, "CKG_DATABASE_PATH", cache)
    monkeypatch.setattr(ckg, "CKG_STORAGE_INFO_FILE", cache / "storage_info.json")
    roots = [tmp_path / "lesson-a", tmp_path / "lesson-b"]
    snapshots = dict.fromkeys(roots, "same-snapshot")
    monkeypatch.setattr(ckg, "get_folder_snapshot_hash", snapshots.__getitem__)
    for root in roots:
        root.mkdir()
        (root / "lesson.py").write_text("def original(): return 1\n", encoding="utf-8")
        database = ckg.CKGDatabase(root)
        del database

    before = {file.name: file.read_bytes() for file in cache.glob("*.db")}
    snapshots[roots[0]] = "changed-snapshot"
    (roots[0] / "lesson.py").write_text("def updated(): return 2\n", encoding="utf-8")
    database = ckg.CKGDatabase(roots[0])
    try:
        assert len(database.query_function("updated")) == 1
    finally:
        del database
    database = ckg.CKGDatabase(roots[1])
    try:
        entries = database.query_function("original")
        assert [entry.file_path for entry in entries] == [(roots[1] / "lesson.py").as_posix()]
        name = database._db_connection.execute("PRAGMA database_list").fetchone()[2]
        assert Path(name).read_bytes() == before[Path(name).name]
    finally:
        del database
