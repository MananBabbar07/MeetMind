# ADR-0012: Database Migration Strategy

- **Status:** Accepted
- **Context:** Schema changes across Phases 1-4 must be versioned, repeatable, reversible, and verified automatically in CI.
- **Options considered:**
  - *Alembic async migrations with deterministic constraint naming conventions and non-native `StrEnum` checks* — Pros: standard SQLAlchemy companion, transactional DDL in PostgreSQL, clean upgrade/downgrade verification, painless enum evolution. Cons: initial migration boilerplate is verbose.
  - *`Base.metadata.create_all` at app startup* — Pros: zero migration files. Cons: cannot evolve existing databases, unsafe for production.
  - *Native PostgreSQL `ENUM` types* — Pros: compact storage. Cons: `ALTER TYPE ... ADD VALUE` cannot easily be rolled back inside Alembic transactions.
- **Decision:** Use Alembic with `async_engine_from_config` (`NullPool`), `MetaData` naming conventions, explicit `CREATE EXTENSION IF NOT EXISTS vector/pgcrypto` inside `0001_initial_schema`, and `native_enum=False` `VARCHAR` + `CHECK` constraints. CI runs `upgrade head -> downgrade base -> upgrade head`.
- **Why:** Guarantees clean bring-up on empty databases (including CI without `init.sql`) and safe forward/backward evolution.
- **Consequences:** Every model change requires a reviewed Alembic revision; `alembic/env.py` imports all ORM models explicitly so autogenerate sees complete metadata.
- **Revisit-when:** Zero-downtime large-table migrations require expand-and-contract deployment automation.
