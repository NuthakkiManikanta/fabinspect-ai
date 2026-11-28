CREATE TABLE audit_logs (
	id INTEGER NOT NULL, 
	created VARCHAR NOT NULL, 
	user VARCHAR, 
	action VARCHAR NOT NULL, 
	resource VARCHAR NOT NULL, 
	outcome VARCHAR NOT NULL, 
	request VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user) REFERENCES users (id)
);

CREATE TABLE inspection_batches (
	id VARCHAR NOT NULL, 
	operator VARCHAR NOT NULL, 
	created VARCHAR NOT NULL, 
	completed VARCHAR, 
	status VARCHAR NOT NULL, 
	submitted INTEGER NOT NULL, 
	counts JSON NOT NULL, 
	seconds FLOAT, 
	PRIMARY KEY (id), 
	CHECK (status IN ('PROCESSING','COMPLETED','INTERRUPTED')), 
	FOREIGN KEY(operator) REFERENCES users (id)
);

CREATE TABLE inspections (
	id VARCHAR NOT NULL, 
	batch VARCHAR, 
	operator VARCHAR NOT NULL, 
	created VARCHAR NOT NULL, 
	filename VARCHAR NOT NULL, 
	model VARCHAR NOT NULL, 
	decision VARCHAR NOT NULL, 
	latency FLOAT, 
	payload JSON NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (decision IN ('PASS','REJECT','HOLD')), 
	FOREIGN KEY(batch) REFERENCES inspection_batches (id), 
	FOREIGN KEY(operator) REFERENCES users (id)
);

CREATE TABLE production_events (
            id INTEGER PRIMARY KEY, session_id TEXT NOT NULL REFERENCES production_sessions(id),
            timestamp TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT);

CREATE TABLE production_inputs (
            session_id TEXT NOT NULL REFERENCES production_sessions(id), position INTEGER NOT NULL,
            filename TEXT NOT NULL, payload BLOB, PRIMARY KEY(session_id, position));

CREATE TABLE production_items (
            session_id TEXT NOT NULL, position INTEGER NOT NULL, cycle INTEGER NOT NULL,
            status TEXT NOT NULL, inspection_id TEXT UNIQUE REFERENCES inspections(id),
            PRIMARY KEY(session_id, position, cycle),
            FOREIGN KEY(session_id, position) REFERENCES production_inputs(session_id, position));

CREATE TABLE production_sessions (
            id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id), status TEXT NOT NULL,
            rate REAL NOT NULL, cycles INTEGER NOT NULL, created TEXT NOT NULL,
            started TEXT, ended TEXT, failure TEXT);

CREATE TABLE schema_extensions (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);

CREATE TABLE sessions (
	digest VARCHAR NOT NULL, 
	user_id VARCHAR NOT NULL, 
	expires FLOAT NOT NULL, 
	PRIMARY KEY (digest), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE system_events (
	id INTEGER NOT NULL, 
	created VARCHAR NOT NULL, 
	request VARCHAR NOT NULL, 
	type VARCHAR NOT NULL, 
	severity VARCHAR NOT NULL, 
	model VARCHAR, 
	details JSON NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE users (
	id VARCHAR NOT NULL, 
	username VARCHAR NOT NULL, 
	password_hash VARCHAR NOT NULL, 
	role VARCHAR NOT NULL, 
	active BOOLEAN NOT NULL, 
	created VARCHAR NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (role IN ('ADMIN','OPERATOR','VIEWER')), 
	UNIQUE (username)
);

CREATE INDEX idx_inspection_payload_classification_status ON inspections(json_extract(payload, '$.classification_status'));

CREATE INDEX idx_inspection_payload_defect_type ON inspections(json_extract(payload, '$.defect_type'));

CREATE INDEX idx_inspection_payload_manual_review_required ON inspections(json_extract(payload, '$.manual_review_required'));

CREATE INDEX idx_inspection_payload_mode ON inspections(json_extract(payload, '$.mode'));

CREATE INDEX idx_production_events ON production_events(session_id, id);

CREATE INDEX idx_production_owner ON production_sessions(owner, created);

CREATE INDEX ix_audit_logs_request ON audit_logs (request);

CREATE INDEX ix_audit_logs_user ON audit_logs (user);

CREATE INDEX ix_inspection_batches_created ON inspection_batches (created);

CREATE INDEX ix_inspection_batches_operator ON inspection_batches (operator);

CREATE INDEX ix_inspections_batch ON inspections (batch);

CREATE INDEX ix_inspections_created ON inspections (created);

CREATE INDEX ix_inspections_decision ON inspections (decision);

CREATE INDEX ix_inspections_model ON inspections (model);

CREATE INDEX ix_inspections_operator ON inspections (operator);

CREATE INDEX ix_sessions_expires ON sessions (expires);

CREATE INDEX ix_sessions_user_id ON sessions (user_id);

CREATE INDEX ix_system_events_created ON system_events (created);

CREATE INDEX ix_system_events_request ON system_events (request);
