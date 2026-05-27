import sqlite3


def convert_database(src: sqlite3.Connection, dst: sqlite3.Connection) -> None:
    src_tables = [
        row[0]
        for row in src.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'android_metadata'"
        ).fetchall()
    ]

    for table in src_tables:
        src_cols = _get_columns(src, table)

        if table == 'streams':
            _copy_streams(src, dst, src_cols)
        elif table == 'playlists':
            _copy_playlists(src, dst, src_cols)
        else:
            _copy_table(src, dst, table, src_cols)
            _copy_indices(src, dst, table)

    _copy_sequence(src, dst)


def _get_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    return [
        row[1]
        for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
    ]


def _create_table_from(conn: sqlite3.Connection, table: str, ddl: str) -> None:
    conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.execute(ddl)


def _copy_table(
    src: sqlite3.Connection,
    dst: sqlite3.Connection,
    table: str,
    cols: list[str],
) -> None:
    src_ddl = _get_create_sql(src, table)
    dst.execute(src_ddl)
    _insert_data(src, dst, table, cols)


def _get_create_sql(conn: sqlite3.Connection, table: str) -> str:
    row = conn.execute(
        f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table}'"
    ).fetchone()
    return row[0]


def _insert_data(
    src: sqlite3.Connection,
    dst: sqlite3.Connection,
    table: str,
    cols: list[str],
) -> None:
    col_list = ', '.join(cols)
    placeholders = ', '.join(['?'] * len(cols))
    rows = src.execute(f"SELECT {col_list} FROM {table}").fetchall()
    if rows:
        dst.executemany(
            f"INSERT INTO {table} ({col_list}) VALUES ({placeholders})",
            rows,
        )


def _copy_indices(
    src: sqlite3.Connection,
    dst: sqlite3.Connection,
    table: str,
) -> None:
    idx_rows = src.execute(
        "SELECT sql FROM sqlite_master WHERE type='index' AND name NOT LIKE 'sqlite_auto%' AND tbl_name=?",
        (table,),
    ).fetchall()
    for (ddl,) in idx_rows:
        dst.execute(ddl)


def _copy_sequence(src: sqlite3.Connection, dst: sqlite3.Connection) -> None:
    seq = src.execute("SELECT name, seq FROM sqlite_sequence").fetchall()
    for name, seq_val in seq:
        updated = dst.execute(
            "UPDATE sqlite_sequence SET seq = ? WHERE name = ?",
            (seq_val, name),
        ).rowcount
        if updated == 0:
            dst.execute(
                "INSERT INTO sqlite_sequence VALUES (?, ?)", (name, seq_val)
            )


STREAMS_DDL = """
CREATE TABLE streams (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    service_id INTEGER NOT NULL,
    url TEXT NOT NULL,
    title TEXT NOT NULL,
    stream_type TEXT NOT NULL,
    duration INTEGER NOT NULL,
    uploader TEXT NOT NULL,
    uploader_url TEXT,
    thumbnail_url TEXT,
    view_count INTEGER,
    textual_upload_date TEXT,
    upload_date INTEGER,
    is_upload_date_approximation INTEGER
)
"""

STREAMS_INDICES = [
    'CREATE UNIQUE INDEX index_streams_service_id_url ON streams (service_id, url)',
]


def _copy_streams(
    src: sqlite3.Connection,
    dst: sqlite3.Connection,
    src_cols: list[str],
) -> None:
    cols_to_copy = [c for c in src_cols if c != 'is_paid']
    _create_table_from(dst, 'streams', STREAMS_DDL)
    for ddl in STREAMS_INDICES:
        dst.execute(ddl)
    _insert_data(src, dst, 'streams', cols_to_copy)


PLAYLISTS_DDL = """
CREATE TABLE playlists (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    name TEXT,
    is_thumbnail_permanent INTEGER NOT NULL,
    thumbnail_stream_id INTEGER NOT NULL,
    display_index INTEGER NOT NULL
)
"""


def _copy_playlists(
    src: sqlite3.Connection,
    dst: sqlite3.Connection,
    src_cols: list[str],
) -> None:
    _create_table_from(dst, 'playlists', PLAYLISTS_DDL)

    rows = src.execute(
        "SELECT uid, name, display_index FROM playlists"
    ).fetchall()
    if rows:
        dst.executemany(
            "INSERT INTO playlists (uid, name, is_thumbnail_permanent, thumbnail_stream_id, display_index) VALUES (?, ?, 0, 0, ?)",
            rows,
        )
