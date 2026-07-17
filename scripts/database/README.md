# Database Scripts

Database initialization and migration helper scripts live here.

## Initial Schema

The first MySQL schema is defined in:

```text
backend/database/init/001_schema.sql
```

Run it against a MySQL 8.0+ database after creating the target database:

```bash
mysql -h 127.0.0.1 -P 3306 -u root -p ai_customer_service < backend/database/init/001_schema.sql
```

See `docs/DATABASE_DESIGN.md` for the ER diagram, table responsibilities, indexes, foreign keys, and scalability notes.
