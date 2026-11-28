# Database and recovery evidence

The live database remains at project runtime/fabinspect.sqlite3. Archived schema DDL was ordered for recreation in memory. The entity relationship diagram comes from the recorded foreign keys. The sample tables use explicit, read-only projections of isolated browser-test databases and omit account and ownership columns. The PNGs are browser screenshots of those query results.

Use schema.sql for column definitions and constraints and the restoration result for integrity, schema extensions and table counts. User and session tables hold account and login state. Inspections and batches hold submitted records and their results. Audit logs and system events retain operational evidence. The production tables hold sessions, queued input positions, cycle items and events. Protected image artifacts live outside SQLite. No operational database file is included.
