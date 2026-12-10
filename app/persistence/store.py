"""Small versioned SQLite store for local sessions and research events."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS schema_meta (version INTEGER NOT NULL);
                INSERT INTO schema_meta(version) SELECT 1 WHERE NOT EXISTS (SELECT 1 FROM schema_meta);
                CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, session_id TEXT NOT NULL, created_at TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL, FOREIGN KEY(session_id) REFERENCES sessions(id));
                CREATE TABLE IF NOT EXISTS evaluation_records (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS evaluation_runs (run_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, metadata TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS evaluation_trials (run_id TEXT NOT NULL, trial_id TEXT NOT NULL, scenario_id TEXT NOT NULL, hypothesis TEXT NOT NULL, condition TEXT NOT NULL, status TEXT NOT NULL, updated_at TEXT NOT NULL, record TEXT, artifacts TEXT NOT NULL DEFAULT '{}', PRIMARY KEY(run_id, trial_id));
                CREATE TABLE IF NOT EXISTS provider_calls (call_id TEXT PRIMARY KEY, run_id TEXT, trial_id TEXT, scenario_id TEXT, condition TEXT, created_at TEXT NOT NULL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS review_scores (run_id TEXT NOT NULL, output_id TEXT NOT NULL, criterion_id TEXT NOT NULL, score TEXT, reviewer_notes TEXT, updated_at TEXT NOT NULL, PRIMARY KEY(run_id, output_id, criterion_id));
                CREATE TABLE IF NOT EXISTS session_exports (export_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, path TEXT NOT NULL);
                UPDATE schema_meta SET version = 2 WHERE version < 2;
            """)

    @staticmethod
    def now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def save_session(self, session_id: str, data: dict) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO sessions(id, created_at, data) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data", (session_id, self.now(), json.dumps(data)))

    def get_session(self, session_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT data FROM sessions WHERE id=?", (session_id,)).fetchone()
        return json.loads(row["data"]) if row else None

    def add_event(self, session_id: str, kind: str, data: dict) -> None:
        with self.connect() as db:
            db.execute("INSERT INTO events VALUES(?,?,?,?,?)", (str(uuid4()), session_id, self.now(), kind, json.dumps(data)))

    def list_events(self, session_id: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT created_at,kind,data FROM events WHERE session_id=? ORDER BY created_at", (session_id,)).fetchall()
        return [{"created_at": row["created_at"], "kind": row["kind"], **json.loads(row["data"])} for row in rows]

    def save_evaluation_record(self, record: dict) -> None:
        """Keep one machine-readable local evaluation record in SQLite."""
        key = f"{record['run_id']}:{record.get('hypothesis')}:{record.get('scenario_id')}:{record.get('condition')}"
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO evaluation_records(id, created_at, data) VALUES(?,?,?)", (key, self.now(), json.dumps(record)))

    def recent_evaluations(self, limit: int = 20) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT data FROM evaluation_records ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(row["data"]) for row in rows]

    def save_run(self, run_id: str, metadata: dict) -> None:
        now = self.now()
        with self.connect() as db:
            db.execute("INSERT INTO evaluation_runs(run_id,created_at,updated_at,metadata) VALUES(?,?,?,?) ON CONFLICT(run_id) DO UPDATE SET updated_at=excluded.updated_at,metadata=excluded.metadata", (run_id, now, now, json.dumps(metadata)))

    def get_run(self, run_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT metadata FROM evaluation_runs WHERE run_id=?", (run_id,)).fetchone()
        return json.loads(row["metadata"]) if row else None

    def save_trial(self, run_id: str, trial_id: str, scenario_id: str, hypothesis: str, condition: str, status: str, record: dict | None, artifacts: dict | None = None) -> None:
        with self.connect() as db:
            if artifacts is None:
                db.execute("INSERT INTO evaluation_trials(run_id,trial_id,scenario_id,hypothesis,condition,status,updated_at,record) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(run_id,trial_id) DO UPDATE SET status=excluded.status,updated_at=excluded.updated_at,record=COALESCE(excluded.record,evaluation_trials.record)", (run_id, trial_id, scenario_id, hypothesis, condition, status, self.now(), json.dumps(record) if record is not None else None))
            else:
                db.execute("INSERT INTO evaluation_trials(run_id,trial_id,scenario_id,hypothesis,condition,status,updated_at,record,artifacts) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(run_id,trial_id) DO UPDATE SET status=excluded.status,updated_at=excluded.updated_at,record=COALESCE(excluded.record,evaluation_trials.record),artifacts=excluded.artifacts", (run_id, trial_id, scenario_id, hypothesis, condition, status, self.now(), json.dumps(record) if record is not None else None, json.dumps(artifacts)))

    def get_trial(self, run_id: str, trial_id: str) -> dict | None:
        with self.connect() as db:
            row = db.execute("SELECT status,record,artifacts FROM evaluation_trials WHERE run_id=? AND trial_id=?", (run_id, trial_id)).fetchone()
        return {"status": row["status"], "record": json.loads(row["record"]) if row["record"] else None, "artifacts": json.loads(row["artifacts"])} if row else None

    def list_trials(self, run_id: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT trial_id,scenario_id,hypothesis,condition,status,record,artifacts FROM evaluation_trials WHERE run_id=? ORDER BY trial_id", (run_id,)).fetchall()
        return [{**dict(row), "record": json.loads(row["record"]) if row["record"] else None, "artifacts": json.loads(row["artifacts"])} for row in rows]

    def save_trial_artifact(self, run_id: str, trial_id: str, artifact_key: str, value: dict) -> None:
        with self.connect() as db:
            row = db.execute("SELECT artifacts FROM evaluation_trials WHERE run_id=? AND trial_id=?", (run_id, trial_id)).fetchone()
            artifacts = json.loads(row["artifacts"]) if row else {}
            artifacts[artifact_key] = value
            db.execute("INSERT INTO evaluation_trials(run_id,trial_id,scenario_id,hypothesis,condition,status,updated_at,record,artifacts) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(run_id,trial_id) DO UPDATE SET updated_at=excluded.updated_at,artifacts=excluded.artifacts", (run_id, trial_id, value.get("scenario_id", ""), value.get("hypothesis", ""), value.get("condition", ""), "running", self.now(), None, json.dumps(artifacts)))

    def save_provider_call(self, record: dict) -> None:
        call_id = record["call_id"]
        with self.connect() as db:
            db.execute("INSERT OR IGNORE INTO provider_calls(call_id,run_id,trial_id,scenario_id,condition,created_at,data) VALUES(?,?,?,?,?,?,?)", (call_id, record.get("run_id"), record.get("trial_id"), record.get("scenario_id"), record.get("condition"), record.get("timestamp") or self.now(), json.dumps(record)))

    def list_provider_calls(self, run_id: str, trial_id: str | None = None) -> list[dict]:
        with self.connect() as db:
            if trial_id is None:
                rows = db.execute("SELECT data FROM provider_calls WHERE run_id=? ORDER BY created_at,call_id", (run_id,)).fetchall()
            else:
                rows = db.execute("SELECT data FROM provider_calls WHERE run_id=? AND trial_id=? ORDER BY created_at,call_id", (run_id, trial_id)).fetchall()
        return [json.loads(row["data"]) for row in rows]

    def save_review_scores(self, run_id: str, rows: list[dict]) -> None:
        with self.connect() as db:
            for row in rows:
                db.execute("INSERT INTO review_scores(run_id,output_id,criterion_id,score,reviewer_notes,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(run_id,output_id,criterion_id) DO UPDATE SET score=excluded.score,reviewer_notes=excluded.reviewer_notes,updated_at=excluded.updated_at", (run_id, row["output_id"], row["criterion_id"], row.get("score") or None, row.get("reviewer_notes", ""), self.now()))

    def get_review_scores(self, run_id: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT output_id,criterion_id,score,reviewer_notes FROM review_scores WHERE run_id=? ORDER BY output_id,criterion_id", (run_id,)).fetchall()
        return [dict(row) for row in rows]

    def list_sessions(self) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT id,data FROM sessions ORDER BY created_at,id").fetchall()
        return [{"id": row["id"], **json.loads(row["data"])} for row in rows]