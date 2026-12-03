"""Tests for SQL closure descendants (B3), scalar disease_name, pool, shared repo, and health cache."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from hpo_link.config import ImmutableDataRequirement
from hpo_link.data.repository import HpoRepository
from hpo_link.exceptions import DataUnavailableError
from hpo_link.immutable_data import canonical_tree_sha256
from hpo_link.ingest.schema import load_schema_sql
from hpo_link.mcp import service_adapters
from hpo_link.runtime_data_identity import _SHA256_CACHE, verify_runtime_identity
from hpo_link.services.annotation_service import AnnotationService


def test_b3_closure_handles_over_10k_descendants_with_honest_total(tmp_path: Path) -> None:
    """B3 regression: >10,000 descendants must never silently truncate totals."""
    db_path = tmp_path / "broad.sqlite"
    root = "HP:0000118"
    n_desc = 10_500
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(load_schema_sql())
        conn.execute(
            "INSERT INTO term (hpo_id, name, name_upper, is_obsolete) VALUES (?, ?, ?, 0)",
            (root, "Phenotypic abnormality", "PHENOTYPIC ABNORMALITY"),
        )
        conn.executemany(
            "INSERT INTO hpo_closure (hpo_id, ancestor_id) VALUES (?, ?)",
            [(root, root), *((f"HP:{1000000 + i:07d}", root) for i in range(n_desc))],
        )
        # Annotate terms past the old 10,000 cap (plus earlier ones to test pagination).
        gene_rows = [
            (str(i), f"GENE{i:04d}", f"GENE{i:04d}", f"HP:{1000000 + 10_400 + i:07d}", None, None)
            for i in range(15)
        ]
        conn.executemany(
            "INSERT INTO gene_phenotype (ncbi_gene_id, gene_symbol, gene_symbol_upper, hpo_id, "
            "frequency, disease_id) VALUES (?, ?, ?, ?, ?, ?)",
            gene_rows,
        )
        disease_rows = [
            (f"OMIM:{100000 + i}", f"Disease {i}", f"HP:{1000000 + 10_400 + i:07d}")
            for i in range(12)
        ]
        conn.executemany(
            "INSERT INTO disease_phenotype (database_id, disease_name, hpo_id) VALUES (?, ?, ?)",
            disease_rows,
        )
        conn.execute(
            "INSERT INTO meta (id, schema_version, hpo_version, hpoa_version) "
            "VALUES (1, 1, '2026-09-01', '2026-09-02')"
        )
        conn.commit()
    finally:
        conn.close()

    repo = HpoRepository(db_path)
    try:
        svc = AnnotationService(repo)
        genes_res = svc.get_genes_for_phenotype(root, limit=5, offset=0, include_descendants=True)
        assert genes_res["total"] == 15
        assert len(genes_res["genes"]) == 5
        assert genes_res["truncated"] is True

        dis_res = svc.get_diseases_for_phenotype(root, limit=5, offset=0, include_descendants=True)
        assert dis_res["total"] == 12
        assert len(dis_res["diseases"]) == 5
        assert dis_res["truncated"] is True
    finally:
        repo.close()


def test_diseases_for_gene_uses_correlated_scalar_subquery(built_test_db: Path) -> None:
    from hpo_link.data.annotations_repository import _DISEASES_FOR_GENE_SELECT

    assert "GROUP BY" not in _DISEASES_FOR_GENE_SELECT
    repo = HpoRepository(built_test_db)
    try:
        rows = repo.diseases_for_gene("symbol", "PAX6", 10)
        assert rows
        assert any(r["disease_name"] is not None for r in rows)
        with repo._connection() as conn:
            plan = " ".join(
                str(r[3])
                for r in conn.execute(
                    "EXPLAIN QUERY PLAN "
                    + _DISEASES_FOR_GENE_SELECT
                    + "WHERE gd.gene_symbol_upper = ? ORDER BY gd.disease_id LIMIT 25 OFFSET 0",
                    ("PAX6",),
                ).fetchall()
            )
            assert "CORRELATED SCALAR SUBQUERY" in plan
            assert "MATERIALIZE" not in plan
    finally:
        repo.close()


def test_builder_uses_delete_journal_mode_and_analyze(built_test_db: Path) -> None:
    conn = sqlite3.connect(built_test_db.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "delete"
        stat_tables = {
            r[0] for r in conn.execute("SELECT DISTINCT tbl FROM sqlite_stat1").fetchall()
        }
        assert "term" in stat_tables
    finally:
        conn.close()


def test_runtime_identity_stat_cache_avoids_rehash_and_invalidates_on_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _SHA256_CACHE.clear()
    compressed_sha256 = hashlib.sha256(b"cache-test").hexdigest()
    root = tmp_path / compressed_sha256
    root.mkdir()
    database = root / "hpo.sqlite"
    conn = sqlite3.connect(database)
    try:
        conn.execute(
            "CREATE TABLE meta (id INTEGER PRIMARY KEY, schema_version INTEGER, "
            "hpo_version TEXT, hpoa_version TEXT)"
        )
        conn.execute("INSERT INTO meta VALUES (1, 1, '2026-09-01', '2026-09-02')")
        conn.commit()
    finally:
        conn.close()

    digest = canonical_tree_sha256(database)
    requirement = ImmutableDataRequirement(
        reference_root=tmp_path,
        release_tag="db-v2026-09-01",
        bundle_url=(
            "https://github.com/berntpopp/hpo-link/releases/download/db-v2026-09-01/"
            "hpo-2026-09-01.sqlite.zst"
        ),
        compressed_sha256=compressed_sha256,
        expanded_tree_sha256=digest,
        schema_version=1,
        hpo_version="2026-09-01",
        hpoa_version="2026-09-02",
        max_compressed_bytes=1024,
        max_expanded_bytes=1024 * 1024,
    )
    (root / "identity.json").write_text(
        json.dumps(
            {
                "release_tag": requirement.release_tag,
                "compressed_sha256": compressed_sha256,
                "expanded_tree_sha256": digest,
                "schema_version": 1,
                "hpo_version": "2026-09-01",
                "hpoa_version": "2026-09-02",
            }
        ),
        encoding="utf-8",
    )

    calls = 0
    real_hash = canonical_tree_sha256

    def counting_hash(path: Path) -> str:
        nonlocal calls
        calls += 1
        return real_hash(path)

    monkeypatch.setattr("hpo_link.runtime_data_identity.canonical_tree_sha256", counting_hash)

    id1 = verify_runtime_identity(database, requirement)
    id2 = verify_runtime_identity(database, requirement)
    assert id1 == id2
    assert calls == 1

    # Appending bytes changes st_size -> invalidates cache -> rehashes and fails pin check.
    with database.open("ab") as fh:
        fh.write(b"\x00")
    with pytest.raises(DataUnavailableError):
        verify_runtime_identity(database, requirement)
    assert calls == 2


def test_shared_repo_bounded_pool_and_reset_closes(
    built_test_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service_adapters.reset_services()
    monkeypatch.setattr(service_adapters.settings.data, "data_dir", built_test_db.parent)
    monkeypatch.setattr(service_adapters.settings.data, "db_filename", built_test_db.name)
    try:
        hpo_svc = service_adapters.get_hpo_service()
        ann_svc = service_adapters.get_annotation_service()
        assert hpo_svc._repo is not None
        assert hpo_svc._repo is ann_svc._repo
        repo = hpo_svc._repo

        with repo._connection() as conn:
            assert conn.execute("PRAGMA query_only").fetchone()[0] == 1
            assert conn.execute("PRAGMA temp_store").fetchone()[0] == 2
            assert conn.execute("PRAGMA cache_size").fetchone()[0] == -2000

        def worker(_idx: int) -> dict[str, object] | None:
            return repo.get_term("HP:0000118")

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(worker, range(40)))
        assert len(results) == 40
        assert repo._pool._created <= 4

        entered = threading.Event()
        release = threading.Event()
        held: list[sqlite3.Connection] = []

        def holder() -> None:
            with repo._connection() as conn:
                held.append(conn)
                entered.set()
                release.wait(timeout=5.0)

        t = threading.Thread(target=holder)
        t.start()
        assert entered.wait(timeout=5.0)
        service_adapters.reset_services()
        release.set()
        t.join(timeout=5.0)
        assert not t.is_alive()

        with pytest.raises(sqlite3.ProgrammingError):
            held[0].execute("SELECT 1")
        with pytest.raises(DataUnavailableError):
            repo.get_term("HP:0000118")
    finally:
        service_adapters.reset_services()


def test_npm_compose_declares_allowed_origins() -> None:
    text = Path("docker/docker-compose.npm.yml").read_text(encoding="utf-8")
    assert 'HPO_LINK_ALLOWED_ORIGINS=["https://hpo-link.genefoundry.org"]' in text


def test_pool_open_connection_closes_conn_on_pragma_error(
    built_test_db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hpo_link.data import pool as pool_mod

    closed = False

    class _FailingConn:
        row_factory: object = None

        def execute(self, _sql: str) -> None:
            raise sqlite3.OperationalError("boom")

        def close(self) -> None:
            nonlocal closed
            closed = True

    monkeypatch.setattr(pool_mod.sqlite3, "connect", lambda *_a, **_kw: _FailingConn())
    with pytest.raises(DataUnavailableError):
        pool_mod.ReadOnlySqlitePool(built_test_db)
    assert closed is True


def test_cached_tree_sha256_uses_dev_and_ctime_and_skips_mid_hash_mutation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hpo_link.runtime_data_identity as rdi

    _SHA256_CACHE.clear()
    db_file = tmp_path / "hpo.sqlite"
    db_file.write_bytes(b"original-bytes")
    rdi._cached_tree_sha256(db_file)
    assert len(_SHA256_CACHE) == 1
    (key,) = tuple(_SHA256_CACHE.keys())
    st = db_file.stat()
    assert key == (str(db_file), st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

    _SHA256_CACHE.clear()
    real_hash = rdi.canonical_tree_sha256

    def mutating_hash(path: Path) -> str:
        digest = real_hash(path)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(path.read_bytes())
        tmp.replace(path)
        return digest

    monkeypatch.setattr(rdi, "canonical_tree_sha256", mutating_hash)
    rdi._cached_tree_sha256(db_file)
    assert not _SHA256_CACHE
