import sqlite3


TARGET_DDLS = {
    'feed': """
CREATE TABLE feed (
    stream_id INTEGER NOT NULL,
    subscription_id INTEGER NOT NULL,
    PRIMARY KEY(stream_id, subscription_id),
    FOREIGN KEY(stream_id) REFERENCES streams(uid) ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY(subscription_id) REFERENCES subscriptions(uid) ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
)
""",
    'feed_group': """
CREATE TABLE feed_group (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    name TEXT NOT NULL,
    icon_id INTEGER NOT NULL,
    sort_order INTEGER NOT NULL
)
""",
    'feed_group_subscription_join': """
CREATE TABLE feed_group_subscription_join (
    group_id INTEGER NOT NULL,
    subscription_id INTEGER NOT NULL,
    PRIMARY KEY(group_id, subscription_id),
    FOREIGN KEY(group_id) REFERENCES feed_group(uid) ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY(subscription_id) REFERENCES subscriptions(uid) ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
)
""",
    'feed_last_updated': """
CREATE TABLE feed_last_updated (
    subscription_id INTEGER NOT NULL,
    last_updated INTEGER,
    PRIMARY KEY(subscription_id),
    FOREIGN KEY(subscription_id) REFERENCES subscriptions(uid) ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
)
""",
    'playlist_stream_join': """
CREATE TABLE playlist_stream_join (
    playlist_id INTEGER NOT NULL,
    stream_id INTEGER NOT NULL,
    join_index INTEGER NOT NULL,
    PRIMARY KEY(playlist_id, join_index),
    FOREIGN KEY(playlist_id) REFERENCES playlists(uid) ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY(stream_id) REFERENCES streams(uid) ON UPDATE CASCADE ON DELETE CASCADE DEFERRABLE INITIALLY DEFERRED
)
""",
    'playlists': """
CREATE TABLE playlists (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    name TEXT,
    is_thumbnail_permanent INTEGER NOT NULL,
    thumbnail_stream_id INTEGER NOT NULL,
    display_index INTEGER NOT NULL
)
""",
    'remote_playlists': """
CREATE TABLE remote_playlists (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    service_id INTEGER NOT NULL,
    name TEXT,
    url TEXT,
    thumbnail_url TEXT,
    uploader TEXT,
    display_index INTEGER NOT NULL,
    stream_count INTEGER
)
""",
    'room_master_table': """
CREATE TABLE room_master_table (id INTEGER PRIMARY KEY,identity_hash TEXT)
""",
    'search_history': """
CREATE TABLE search_history (
    creation_date INTEGER,
    service_id INTEGER NOT NULL,
    search TEXT,
    id INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL
)
""",
    'stream_history': """
CREATE TABLE stream_history (
    stream_id INTEGER NOT NULL,
    access_date INTEGER NOT NULL,
    repeat_count INTEGER NOT NULL,
    PRIMARY KEY(stream_id, access_date),
    FOREIGN KEY(stream_id) REFERENCES streams(uid) ON UPDATE CASCADE ON DELETE CASCADE
)
""",
    'stream_state': """
CREATE TABLE stream_state (
    stream_id INTEGER NOT NULL,
    progress_time INTEGER NOT NULL,
    PRIMARY KEY(stream_id),
    FOREIGN KEY(stream_id) REFERENCES streams(uid) ON UPDATE CASCADE ON DELETE CASCADE
)
""",
    'streams': """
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
""",
    'subscriptions': """
CREATE TABLE subscriptions (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    service_id INTEGER NOT NULL,
    url TEXT,
    name TEXT,
    avatar_url TEXT,
    subscriber_count INTEGER,
    description TEXT,
    notification_mode INTEGER NOT NULL
)
""",
}

TARGET_INDICES = [
    'CREATE INDEX index_feed_group_sort_order ON feed_group (sort_order)',
    'CREATE INDEX index_feed_group_subscription_join_subscription_id ON feed_group_subscription_join (subscription_id)',
    'CREATE INDEX index_feed_subscription_id ON feed (subscription_id)',
    'CREATE UNIQUE INDEX index_playlist_stream_join_playlist_id_join_index ON playlist_stream_join (playlist_id, join_index)',
    'CREATE INDEX index_playlist_stream_join_stream_id ON playlist_stream_join (stream_id)',
    'CREATE UNIQUE INDEX index_remote_playlists_service_id_url ON remote_playlists (service_id, url)',
    'CREATE INDEX index_search_history_search ON search_history (search)',
    'CREATE INDEX index_stream_history_stream_id ON stream_history (stream_id)',
    'CREATE UNIQUE INDEX index_streams_service_id_url ON streams (service_id, url)',
    'CREATE UNIQUE INDEX index_subscriptions_service_id_url ON subscriptions (service_id, url)',
]


def convert_database(src: sqlite3.Connection, dst: sqlite3.Connection) -> None:
    src_tables = [
        row[0]
        for row in src.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'android_metadata'"
        ).fetchall()
    ]

    created = set()
    for table in src_tables:
        ddl = TARGET_DDLS.get(table)
        if ddl is None:
            continue
        dst.execute(f'DROP TABLE IF EXISTS "{table}"')
        dst.execute(ddl)
        created.add(table)
        _copy_data(src, dst, table)

    for ddl in TARGET_INDICES:
        table = ddl.rsplit(' ON ', 1)[1].split(' (', 1)[0]
        if table in created:
            dst.execute(ddl)

    _copy_sequence(src, dst)


def _copy_data(src: sqlite3.Connection, dst: sqlite3.Connection, table: str) -> None:
    src_cols = [row[1] for row in src.execute(f'PRAGMA table_info("{table}")')]
    dst_col_set = {row[1] for row in dst.execute(f'PRAGMA table_info("{table}")')}

    if table == 'playlists':
        shared = [c for c in src_cols if c in dst_col_set and c != 'thumbnail_url']
        extra = [c for c in dst_col_set - set(shared) - {'thumbnail_url'}]
        col_list = ', '.join(shared)
        extra_list = ', '.join(extra)
        placeholders = ', '.join('?' for _ in shared)
        extra_placeholders = ', '.join('?' for _ in extra)
        rows = src.execute(f'SELECT {col_list} FROM playlists').fetchall()
        if rows:
            dst.executemany(
                f'INSERT INTO playlists ({col_list}, {extra_list}) VALUES ({placeholders}, {extra_placeholders})',
                [(*r, *([0] * len(extra))) for r in rows],
            )
        return

    common = [c for c in src_cols if c in dst_col_set]
    if not common:
        return

    col_list = ', '.join(common)
    placeholders = ', '.join('?' for _ in common)
    rows = src.execute(f'SELECT {col_list} FROM "{table}"').fetchall()
    if rows:
        dst.executemany(
            f'INSERT INTO "{table}" ({col_list}) VALUES ({placeholders})',
            rows,
        )


def _copy_sequence(src: sqlite3.Connection, dst: sqlite3.Connection) -> None:
    seq = src.execute('SELECT name, seq FROM sqlite_sequence').fetchall()
    for name, seq_val in seq:
        updated = dst.execute(
            'UPDATE sqlite_sequence SET seq = ? WHERE name = ?',
            (seq_val, name),
        ).rowcount
        if updated == 0:
            dst.execute(
                'INSERT INTO sqlite_sequence VALUES (?, ?)', (name, seq_val)
            )
