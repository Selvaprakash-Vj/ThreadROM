"""Private append-only quarantine snapshots, not a training dataset.

The only public write path recollects under current trusted authority pins.
SQLite transactions publish batch bytes and identity metadata together. No
historical response reader, release authority, or automatic training exists here.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import sqlite3
import stat

from threadrom.engineering_gateway import ATLAS, POLICY, _digest, _file, _require, _sha
from threadrom.engineering_observations import canonical, digest, collect_registered_observations

APP_ID = 0x54524F4D
VERSION = 1
DDL = (
    'CREATE TABLE batches (sha TEXT PRIMARY KEY NOT NULL, payload BLOB NOT NULL, row_count INTEGER NOT NULL CHECK(row_count >= 0))',
    'CREATE TABLE observations (id TEXT PRIMARY KEY NOT NULL, semantic_sha TEXT NOT NULL, first_batch TEXT NOT NULL REFERENCES batches(sha))',
    'CREATE TABLE batch_members (batch_sha TEXT NOT NULL REFERENCES batches(sha), observation_id TEXT NOT NULL REFERENCES observations(id), PRIMARY KEY(batch_sha, observation_id))',
)


@dataclass(frozen=True)
class RegistryReceipt:
    batch_sha256: str
    batch_observations: int
    new_observations: int
    reused_observations: int
    unique_observations: int
    batch_count: int
    replay: bool
    training_authorized: bool = False
    dataset_admission_authorized: bool = False


def _check_path(path: Path, *, directory: bool, missing_leaf: bool = False) -> None:
    # Reject symlinks, Windows junctions and all other reparse points, including
    # ancestors. This is not a defense against a concurrent malicious local user.
    for node in (*reversed(path.parents), path):
        try:
            info = node.lstat()
        except FileNotFoundError:
            _require(missing_leaf and node == path, 'Registry parent unavailable')
            continue
        _require(not stat.S_ISLNK(info.st_mode) and not
                 (getattr(info, 'st_file_attributes', 0) & 0x400), 'Linked registry path')
        _require(stat.S_ISDIR(info.st_mode) if node != path or directory else
                 stat.S_ISREG(info.st_mode), 'Unexpected registry path type')


def _database_path(root: Path, directory: Path) -> Path:
    _require(directory.is_absolute() and '..' not in directory.parts, 'Registry directory must be absolute')
    _check_path(directory, directory=True)
    directory = directory.resolve(strict=True)
    _require(not directory.is_relative_to(root) and not root.is_relative_to(directory),
             'Registry must be in a separate dedicated directory outside repository')
    db = directory / 'observations_v1.sqlite3'
    _check_path(db, directory=False, missing_leaf=True)
    for suffix in ('-journal', '-wal', '-shm'):
        _check_path(Path(str(db) + suffix), directory=False, missing_leaf=True)
    return db


def _semantic_sha(row: dict) -> str:
    # The atlas digest changes when unrelated new cases are registered. Preserve
    # it in the complete batch bytes, but exclude just that contextual digest
    # from deduplication. Any actual input/evidence/response change is a conflict.
    comparable = dict(row)
    source = dict(row['input_source'])
    if source.get('kind') == 'PINNED_ATLAS_INPUTS':
        _require(source.get('path') == ATLAS, 'Invalid atlas input provenance')
        del source['sha256']
    comparable['input_source'] = source
    return digest(canonical(comparable))


def _fresh_rows(batch):
    _require(not batch.training_authorized and not batch.dataset_admission_authorized,
             'Unexpected batch authorization')
    _require(digest(batch.payload) == batch.sha256, 'Batch byte mismatch')
    obj = json.loads(batch.payload)
    _require(canonical(obj) == batch.payload and obj['schema'] == 'threadrom.engineering.observation_batch.v1'
             and obj['status'] == 'QUARANTINED_NOT_ADMITTED'
             and obj['training_authorized'] is False and obj['dataset_admission_authorized'] is False,
             'Unexpected quarantine contract')
    rows = obj['rows']
    _require(len(rows) == batch.observation_count and obj['counts'] == dict(batch.counts), 'Batch accounting mismatch')
    index = {}
    for row in rows:
        ident = {key: row[key] for key in ('case_hash', 'target_id', 'run_id', 'trial_index')}
        key = row['observation_id']
        _require(_digest(key) and key == digest(canonical(ident)) and key not in index
                 and row['status'] == 'QUARANTINED_CACHED_OBSERVATION_NOT_ADMITTED', 'Invalid quarantine identity')
        index[key] = _semantic_sha(row)
    return obj, index


def _schema(con, *, fresh):
    if fresh:
        _require(con.execute('PRAGMA application_id').fetchone()[0] == 0 and
                 con.execute('PRAGMA user_version').fetchone()[0] == 0 and
                 not con.execute('SELECT name FROM sqlite_master').fetchall(), 'Foreign database')
        for statement in DDL:
            con.execute(statement)
        con.execute(f'PRAGMA application_id={APP_ID}')
        con.execute(f'PRAGMA user_version={VERSION}')
    _require(con.execute('PRAGMA application_id').fetchone()[0] == APP_ID and
             con.execute('PRAGMA user_version').fetchone()[0] == VERSION, 'Registry version mismatch')
    schema = {row[0] for row in con.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL")}
    _require(schema == set(DDL), 'Unexpected registry schema')
    _require(not con.execute('PRAGMA foreign_key_check').fetchall(), 'Registry metadata referential integrity failure')


def register_current_observations(*, repo_root: Path, registry_directory: Path,
                                  expected_atlas_sha256: str, expected_policy_sha256: str,
                                  owner_authorizes_private_quarantine_write: bool = False,
                                  case_scope: tuple[tuple[str, str], ...] | None = None) -> RegistryReceipt:
    """Recollect and persist only the newly cleared snapshot. Explicit local write.

    Directory must already exist and be owner-controlled; this module does not
    configure encryption or ACLs. Existing batch bytes are only accessed for
    exact replay of the freshly cleared batch. Historical identities/digests
    may be queried internally for deduplication; no labels are returned.
    """
    _require(owner_authorizes_private_quarantine_write is True, 'Private registry write not authorized')
    root = Path(repo_root).resolve(strict=True)
    db = _database_path(root, Path(registry_directory))
    batch = collect_registered_observations(repo_root=root, expected_atlas_sha256=expected_atlas_sha256,
                                           expected_policy_sha256=expected_policy_sha256, case_scope=case_scope)
    obj, index = _fresh_rows(batch)
    _require(obj['authority_pins'][ATLAS] == expected_atlas_sha256 and
             obj['authority_pins'][POLICY] == expected_policy_sha256, 'Unexpected batch authority')
    # The caller must not run a concurrent FEM admission transaction. Recheck
    # both before opening the database and after acquiring the database lock.
    def recheck():
        for path, sha in obj['authority_pins'].items():
            _require(_sha(_file(root, path)) == sha, 'Authority drift before persistence')
        for row in obj['rows']:
            for source in (row['source'], row['input_source'], row['manifest_source']):
                _require(_sha(_file(root, source['path'])) == source['sha256'], 'Evidence drift before persistence')
    recheck()
    db = _database_path(root, Path(registry_directory))
    fresh = not db.exists()
    # Mode=rw for an existing database; do not silently recreate a vanished one.
    con = sqlite3.connect(db.as_uri() + ('?mode=rwc' if fresh else '?mode=rw'), uri=True,
                          isolation_level=None, timeout=30)
    try:
        con.execute('PRAGMA foreign_keys=ON')
        con.execute('PRAGMA trusted_schema=OFF')
        # Default rollback journalling; refuse externally changed journal mode.
        _require(con.execute('PRAGMA journal_mode').fetchone()[0] == 'delete', 'Unexpected registry journal mode')
        con.execute('PRAGMA synchronous=FULL')
        con.execute('BEGIN IMMEDIATE')
        recheck()
        # A concurrent initializer can win the lock. Validate its schema rather
        # than overwrite it. An existing empty/foreign database is rejected.
        _schema(con, fresh=fresh and con.execute('PRAGMA application_id').fetchone()[0] == 0)
        prior = con.execute('SELECT row_count FROM batches WHERE sha=?', (batch.sha256,)).fetchone()
        if prior is not None:
            _require(prior[0] == len(index), 'Stored batch count mismatch')
            stored = con.execute('SELECT payload FROM batches WHERE sha=?', (batch.sha256,)).fetchone()[0]
            _require(stored == batch.payload, 'Stored batch byte mismatch')
            members = {r[0] for r in con.execute('SELECT observation_id FROM batch_members WHERE batch_sha=?', (batch.sha256,))}
            _require(members == set(index), 'Stored batch membership mismatch')
        else:
            con.execute('INSERT INTO batches VALUES (?,?,?)', (batch.sha256, batch.payload, len(index)))
        added = 0
        for key, semantic in index.items():
            existing = con.execute('SELECT semantic_sha FROM observations WHERE id=?', (key,)).fetchone()
            if existing is None:
                _require(prior is None, 'Missing replay identity')
                con.execute('INSERT INTO observations VALUES (?,?,?)', (key, semantic, batch.sha256))
                added += 1
            else:
                _require(existing[0] == semantic, 'Conflicting observation for existing execution identity')
            if prior is None:
                con.execute('INSERT INTO batch_members VALUES (?,?)', (batch.sha256, key))
        receipt = RegistryReceipt(batch.sha256, len(index), added, len(index)-added,
                                  con.execute('SELECT count(*) FROM observations').fetchone()[0],
                                  con.execute('SELECT count(*) FROM batches').fetchone()[0], prior is not None)
        con.execute('COMMIT')
        return receipt
    finally:
        if con.in_transaction:
            con.execute('ROLLBACK')
        con.close()
