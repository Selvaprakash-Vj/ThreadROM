"""Transactional model lifecycle rehearsal, restricted to generated synthetic fixtures.

This is NOT a production model registry or an authority for real FEM training.
No external model, dataset, evaluation or active-production pointer is accepted.
The persisted artifacts remain nondeployable; switches affect only a sandbox pointer.
"""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
import stat

from threadrom.engineering_learning import canonical, sha, need, run_synthetic_growth_demo

APP_ID = 0x54524D53
DB_NAME = 'synthetic_models_v1.sqlite3'
SCHEMA = (
    'CREATE TABLE models (id TEXT PRIMARY KEY, payload BLOB NOT NULL)',
    'CREATE TABLE evaluation (id INTEGER PRIMARY KEY CHECK(id=1), payload BLOB NOT NULL)',
    'CREATE TABLE pointer (id INTEGER PRIMARY KEY CHECK(id=1), model TEXT NOT NULL REFERENCES models(id), revision INTEGER NOT NULL CHECK(revision>=0))',
    'CREATE TABLE events (revision INTEGER PRIMARY KEY, action TEXT NOT NULL, previous TEXT REFERENCES models(id), model TEXT NOT NULL REFERENCES models(id), digest TEXT NOT NULL)',
)


def _plain(path, directory=False):
    s = path.lstat()
    need(not stat.S_ISLNK(s.st_mode) and not getattr(s, 'st_file_attributes', 0) & 0x400,
         'LINKED_SANDBOX_PATH')
    need(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode), 'INVALID_SANDBOX_PATH')
    if not directory:
        need(s.st_nlink == 1, 'LINKED_SANDBOX_DATABASE')


class SyntheticModelLifecycle:
    """Reopen an isolated sandbox. Recompute the fixture, never load real model inputs."""
    def __init__(self, directory):
        p = Path(directory).absolute()
        for a in reversed(p.parents):
            _plain(a, True)
        _plain(p, True)
        self.path = p / DB_NAME
        self.result = run_synthetic_growth_demo()
        self.parent = self.result['parent']['model_sha256']
        self.candidate = self.result['candidate']['model_sha256']
        need(self.parent != self.candidate, 'IDENTICAL_MODEL_IDS')
        for artifact in (self.result['parent'], self.result['candidate']):
            need(artifact['model_sha256'] == sha(canonical(artifact['content']))
                 and artifact['content']['deployable'] is False, 'UNSAFE_SYNTHETIC_ARTIFACT')
        need(self.result['candidate']['content']['parent_model_sha256'] == self.parent
             and self.result['promotion_authorized'] is False
             and self.result['real_fem_training_authorized'] is False,
             'UNSAFE_SYNTHETIC_RESULT')
        self.models = {self.parent: canonical(self.result['parent']),
                       self.candidate: canonical(self.result['candidate'])}
        self.receipt = canonical(self.result)

    @contextmanager
    def _transaction(self, create=False):
        _plain(self.path.parent, True)
        if create:
            # Never overwrite an existing DB, even an empty file.
            with self.path.open('xb'):
                pass
        _plain(self.path)
        conn = sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True, timeout=5,
                               isolation_level=None)
        try:
            conn.execute('PRAGMA foreign_keys=ON')
            conn.execute('PRAGMA trusted_schema=OFF')
            conn.execute('BEGIN IMMEDIATE')
            yield conn
            conn.execute('COMMIT')
        except BaseException:
            if conn.in_transaction:
                conn.execute('ROLLBACK')
            raise
        finally:
            conn.close()

    def _eligible(self):
        c = self.result['comparison']
        return (c['disposition'] == 'SYNTHETIC_IMPROVEMENT_OBSERVED'
                and not c['reasons'] and c['lost_coverage'] == 0
                and c['common_groups'] >= 4 and c['promotion_authorized'] is False)

    def _event(self, revision, action, previous, model, prior_digest):
        return sha(canonical({'revision': revision, 'action': action,
                              'previous': previous, 'model': model,
                              'prior_digest': prior_digest, 'evaluation_sha256': sha(self.receipt)}))

    def _append(self, conn, revision, action, previous, model, prior_digest):
        digest = self._event(revision, action, previous, model, prior_digest)
        conn.execute('INSERT INTO events VALUES (?,?,?,?,?)', (revision, action, previous, model, digest))
        return digest

    def initialize(self):
        """Explicit one-time initialization in a newly allocated sandbox directory."""
        with self._transaction(create=True) as conn:
            conn.execute(f'PRAGMA application_id={APP_ID}')
            conn.execute('PRAGMA user_version=1')
            for sql in SCHEMA:
                conn.execute(sql)
            conn.executemany('INSERT INTO models VALUES (?,?)', sorted(self.models.items()))
            conn.execute('INSERT INTO evaluation VALUES (1,?)', (self.receipt,))
            conn.execute('INSERT INTO pointer VALUES (1,?,0)', (self.parent,))
            self._append(conn, 0, 'INITIALIZE', None, self.parent, None)
            return self._verify(conn)

    def _verify(self, conn):
        need(conn.execute('PRAGMA application_id').fetchone() == (APP_ID,)
             and conn.execute('PRAGMA user_version').fetchone() == (1,), 'FOREIGN_SANDBOX_DATABASE')
        schema = conn.execute("SELECT sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
        need(sorted(x[0] for x in schema) == sorted(SCHEMA), 'SANDBOX_SCHEMA_DRIFT')
        need(conn.execute('PRAGMA quick_check').fetchall() == [('ok',)]
             and not conn.execute('PRAGMA foreign_key_check').fetchall(), 'SANDBOX_DATABASE_INTEGRITY')
        need(dict(conn.execute('SELECT id,payload FROM models')) == self.models, 'MODEL_ARTIFACT_DRIFT')
        need(conn.execute('SELECT id,payload FROM evaluation').fetchall() == [(1,self.receipt)], 'EVALUATION_RECEIPT_DRIFT')
        events = conn.execute('SELECT revision,action,previous,model,digest FROM events ORDER BY revision').fetchall()
        need(bool(events), 'MISSING_EVENT_HISTORY')
        previous = None; prior_digest = None
        for i,(revision, action, old, model, digest) in enumerate(events):
            need(revision == i and old == previous, 'EVENT_HISTORY_DRIFT')
            if i == 0:
                valid = action == 'INITIALIZE' and model == self.parent
            elif action == 'PROMOTE_SANDBOX':
                valid = old == self.parent and model == self.candidate and self._eligible()
            else:
                valid = action == 'ROLLBACK_SANDBOX' and old == self.candidate and model == self.parent
            need(valid and digest == self._event(i,action,old,model,prior_digest), 'EVENT_HISTORY_DRIFT')
            previous, prior_digest = model,digest
        revision = len(events)-1
        need(conn.execute('SELECT id,model,revision FROM pointer').fetchall() == [(1,previous,revision)], 'POINTER_HISTORY_DRIFT')
        return {'synthetic_active_model_sha256':previous,'revision':revision,
                'event_count':len(events),'model_count':len(self.models),'event_head_sha256':prior_digest,
                'real_fem_training_authorized':False,'production_promotion_authorized':False,
                'production_pointer_changed':False}

    def status(self):
        with self._transaction() as conn:
            return self._verify(conn)

    def switch(self, *, action, expected_model, expected_revision, authorize_synthetic_switch=False):
        need(authorize_synthetic_switch is True, 'SYNTHETIC_SWITCH_NOT_AUTHORIZED')
        need(type(expected_revision) is int and expected_revision >= 0, 'INVALID_EXPECTED_REVISION')
        with self._transaction() as conn:
            state = self._verify(conn)
            need((state['synthetic_active_model_sha256'],state['revision']) ==
                 (expected_model,expected_revision), 'STALE_SANDBOX_POINTER')
            if action == 'PROMOTE_SANDBOX':
                need(expected_model == self.parent and self._eligible(), 'SYNTHETIC_CANDIDATE_NOT_ELIGIBLE')
                new = self.candidate
            elif action == 'ROLLBACK_SANDBOX':
                need(expected_model == self.candidate, 'INVALID_ROLLBACK_PARENT')
                new = self.parent
            else:
                raise RuntimeError('INVALID_SYNTHETIC_ACTION')
            revision = expected_revision+1
            cur = conn.execute('UPDATE pointer SET model=?, revision=? WHERE id=1 AND model=? AND revision=?',
                               (new,revision,expected_model,expected_revision))
            need(cur.rowcount == 1, 'STALE_SANDBOX_POINTER')
            self._append(conn,revision,action,expected_model,new,state['event_head_sha256'])
            return self._verify(conn)
