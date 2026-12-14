# Preserving company text on Azure SQL

Use this procedure for an existing Recon database **before** the world seed.
SQLAlchemy creates missing tables and indexes on startup. It leaves existing
column types alone. Fresh databases use the new model. SQLite needs no DDL.

| Column in `dbo.companies` | Previous type | Required type | Nullable | Index |
| --- | --- | --- | --- | --- |
| `name` | varchar(200) | nvarchar(200) | No | ix_companies_name |
| `website` | varchar(200) | nvarchar(200) | Yes | None |
| `country` | varchar(100) | nvarchar(100) | No | ix_companies_country |

Keep `industry`, `size_range`, `ix_companies_industry`, IDs and all foreign keys
unchanged. The [fixture audit](../data/fixtures/territory/README.md) explains
the column selection.

## Prepare and inspect

1. Rehearse on an isolated restore first. Confirm the correct server, database
   and schema, backup retention and a tested recovery path. Record a UTC restore
   point after pausing writes. Allow space for the larger data, tempdb snapshot,
   index rebuilds and transaction log. Schedule downtime for exclusive locks.
2. Pause API instances including startup, background jobs and all imports.
   Keep writes paused through verification and seeding. Use a dedicated session
   with metadata visibility and DDL permissions. Keep credentials out of scripts.
3. Save the table and dependency definitions, including index options, and
   capture the following results before and after the migration.

```sql
SELECT @@SERVERNAME AS server_name, DB_NAME() AS database_name,
       DATABASEPROPERTYEX(DB_NAME(), 'Collation') AS database_collation;
DECLARE @obj int = OBJECT_ID(N'dbo.companies', N'U');
SELECT c.name, TYPE_NAME(c.user_type_id) AS data_type,
       c.max_length AS bytes, c.is_nullable, c.collation_name
FROM sys.columns AS c WHERE c.object_id = @obj;

SELECT i.name, i.type_desc, i.is_unique, i.is_disabled, i.filter_definition,
       c.name AS column_name, ic.key_ordinal, ic.is_descending_key,
       ic.is_included_column
FROM sys.indexes AS i
JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
WHERE i.object_id = @obj
ORDER BY i.index_id, ic.index_column_id;

SELECT s.name, c.name AS column_name, s.filter_definition
FROM sys.stats AS s
JOIN sys.stats_columns AS sc ON sc.object_id = s.object_id AND sc.stats_id = s.stats_id
JOIN sys.columns AS c ON c.object_id = sc.object_id AND c.column_id = sc.column_id
WHERE s.object_id = @obj AND s.user_created = 1;

SELECT COUNT_BIG(*) AS companies,
       MAX(DATALENGTH(CONVERT(nvarchar(max), name))) AS name_bytes,
       MAX(DATALENGTH(CONVERT(nvarchar(max), website))) AS website_bytes,
       MAX(DATALENGTH(CONVERT(nvarchar(max), country))) AS country_bytes
FROM dbo.companies;
```

If all three columns already match the target, skip the DDL and verify the
indexes. The expected target sizes in `sys.columns` are **400, 400, 200 bytes**
in table order above. Stop for mixed types, unexpected nullability or lengths,
or values exceeding those limits. Check for custom collations because
[ALTER COLUMN defaults to the database collation](https://learn.microsoft.com/en-us/sql/t-sql/statements/alter-table-transact-sql?view=azuresqldb-current).

Only use the following batch for the original schema with two ordinary,
ascending, nonunique, single-key nonclustered indexes on name and country.
Review included columns, filtered indexes, custom options, user statistics,
constraints, computed columns, full-text indexes and schema-bound objects.
If dependencies differ, stop and prepare a reviewed variant that preserves
their exact definitions and collations. Never drop an unknown dependency.

## Rehearse and apply

Run the whole block in one session with no outer transaction. Set `@target`
to the verified database name. The default `@apply = 0` performs real DDL and
rolls it back, so rehearse on the copy. Then test a commit and the seed there.
Only set `@apply = 1` for an intended, approved commit. Do not start the seed
inside this transaction.

```sql
DECLARE @target sysname = NULL, @apply bit = 0;
IF @target IS NULL OR DB_NAME() <> @target
    THROW 50000, 'Check the target database.', 1;
IF @@TRANCOUNT <> 0 OR (@@OPTIONS & 2) <> 0
    THROW 50001, 'Use a fresh session with implicit transactions off.', 1;
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;
    DECLARE @obj int = OBJECT_ID(N'dbo.companies', N'U');
    DECLARE @collation sysname = CONVERT(sysname, DATABASEPROPERTYEX(DB_NAME(), 'Collation'));
    DECLARE @columns TABLE (col sysname, units int, nullable bit);
    INSERT INTO @columns VALUES (N'name', 200, 0), (N'website', 200, 1), (N'country', 100, 0);

    IF (SELECT COUNT(*) FROM sys.columns AS c JOIN @columns AS e ON c.name = e.col
        WHERE c.object_id = @obj AND c.user_type_id = TYPE_ID(N'varchar')
          AND c.max_length = e.units AND c.is_nullable = e.nullable
          AND c.collation_name = @collation) <> 3
        THROW 50002, 'Unexpected source columns or collation.', 1;

    IF (SELECT COUNT(*) FROM sys.indexes AS i
        JOIN sys.index_columns AS ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
        JOIN sys.columns AS c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
        WHERE i.object_id = @obj AND i.type = 2 AND i.is_unique = 0
          AND i.is_disabled = 0 AND i.has_filter = 0 AND i.is_hypothetical = 0
          AND ic.key_ordinal = 1 AND ic.is_descending_key = 0
          AND ((i.name = N'ix_companies_name' AND c.name = N'name')
            OR (i.name = N'ix_companies_country' AND c.name = N'country'))
          AND (SELECT COUNT(*) FROM sys.index_columns AS x
               WHERE x.object_id = i.object_id AND x.index_id = i.index_id) = 1) <> 2
        THROW 50003, 'Unexpected index definitions.', 1;

    -- Save the decoded text by ID as bytes for an exact, NULL-safe comparison.
    SELECT id,
           CONVERT(varbinary(max), CONVERT(nvarchar(max), name)) AS name_bytes,
           CONVERT(varbinary(max), CONVERT(nvarchar(max), website)) AS website_bytes,
           CONVERT(varbinary(max), CONVERT(nvarchar(max), country)) AS country_bytes
    INTO #original
    FROM dbo.companies WITH (TABLOCKX, HOLDLOCK);

    IF EXISTS (SELECT 1 FROM #original WHERE DATALENGTH(name_bytes) > 400
               OR DATALENGTH(website_bytes) > 400 OR DATALENGTH(country_bytes) > 200)
        THROW 50004, 'A value exceeds the target length.', 1;

    DROP INDEX ix_companies_name ON dbo.companies;
    DROP INDEX ix_companies_country ON dbo.companies;
    ALTER TABLE dbo.companies ALTER COLUMN name nvarchar(200) NOT NULL;
    ALTER TABLE dbo.companies ALTER COLUMN website nvarchar(200) NULL;
    ALTER TABLE dbo.companies ALTER COLUMN country nvarchar(100) NOT NULL;
    CREATE NONCLUSTERED INDEX ix_companies_name ON dbo.companies (name);
    CREATE NONCLUSTERED INDEX ix_companies_country ON dbo.companies (country);

    IF (SELECT COUNT(*) FROM sys.columns AS c JOIN @columns AS e ON c.name = e.col
        WHERE c.object_id = @obj AND c.user_type_id = TYPE_ID(N'nvarchar')
          AND c.max_length = 2 * e.units AND c.is_nullable = e.nullable
          AND c.collation_name = @collation) <> 3
        THROW 50005, 'Column verification failed.', 1;

    IF (SELECT COUNT_BIG(*) FROM #original) <> (SELECT COUNT_BIG(*) FROM dbo.companies)
       OR EXISTS (
           SELECT id, name_bytes, website_bytes, country_bytes FROM #original
           EXCEPT
           SELECT id, CONVERT(varbinary(max), name), CONVERT(varbinary(max), website),
                  CONVERT(varbinary(max), country) FROM dbo.companies
       )
        THROW 50006, 'Company IDs or text changed.', 1;

    DROP TABLE #original;
    IF @apply = 1
        COMMIT TRANSACTION;
    ELSE
        ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
```

## Verify before reopening

- Repeat the inspection queries in a new batch. Check row count, types, byte
  lengths, nullability, collations, enabled indexes and saved definitions.
  A rehearsal with rollback must leave the original schema intact.
- Conversion preserves what SQL Server can decode now. It cannot recover text
  lost on an earlier import. Compare suspect names, countries and URLs with
  the UTF-8 fixture and trusted backups **before reseeding**. Review ambiguous
  matches by ID, location and other attributes. A damaged key can create a
  duplicate, and an existing exact key skips even a damaged URL. Do not delete
  companies, reset contacts or clear erasure fingerprints to force a reload.
- On the isolated copy, use the new application and its pyodbc configuration.
  Check exact returned values for multilingual names, countries and websites
  against the source, including the associated locations and fictional people.
  Run `uv run python -m recon.territory.seed` twice with a single writer.
  A clean database with these fixtures yields 1,941 samples plus 99,999 new
  world companies, 101,940 locations and 204,373 contacts. A second run adds
  zero. On populated databases account for existing keys, edits and erasures.
- After an approved migration and verification, use the updated code for any
  intended seed, then restart API instances to clear cached results. The seed
  commits per batch. If a batch fails, inspect the cause and prior commits
  before retrying. The schema transaction does not undo seed writes.

## Recovery

On a caught error the batch rolls back both the column and index changes and
rethrows. After interruption or timeout, check `XACT_STATE()` and `@@TRANCOUNT`
on the dedicated connection and roll back any open transaction. Confirm the
actual schema and data before retrying, including when the commit outcome is
unknown. See Microsoft's [transaction error handling](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/try-catch-transact-sql?view=azuresqldb-current).

After commit, prefer a forward correction. Reverting to varchar can destroy
new text. If recovery is required, stop writes and use
[Azure SQL point-in-time restore](https://learn.microsoft.com/en-us/azure/azure-sql/database/recovery-using-backups?view=azuresql)
to a separate database. Validate it and reconcile later writes, deletions,
opt-outs and erasure fingerprints before any controlled switch. Keep the
original database available for comparison.
