# Database Initialization

MySQL schema initialization scripts and seed data live here.

## Files

- `001_schema.sql`: first production-oriented MySQL schema.

## Usage

Create the target database, then run:

```bash
mysql -h 127.0.0.1 -P 3306 -u root -p ai_customer_service < backend/database/init/001_schema.sql
```

See `docs/DATABASE_DESIGN.md` for the ER diagram, indexes, foreign keys, and lifecycle notes.
