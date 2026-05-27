import sqlite3

from tools.db_converter import convert_database

PIPEPIPE_STREAMS = """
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
    is_upload_date_approximation INTEGER,
    is_paid INTEGER NOT NULL DEFAULT 0
)
"""

NEWPIPE_STREAMS = """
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

PIPEPIPE_PLAYLISTS = """
CREATE TABLE playlists (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    name TEXT,
    display_index INTEGER NOT NULL DEFAULT 0,
    thumbnail_url TEXT
)
"""

NEWPIPE_PLAYLISTS = """
CREATE TABLE playlists (
    uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
    name TEXT,
    is_thumbnail_permanent INTEGER NOT NULL,
    thumbnail_stream_id INTEGER NOT NULL,
    display_index INTEGER NOT NULL
)
"""


def pipepipe_db():
    src = sqlite3.connect(':memory:')
    src.execute("PRAGMA foreign_keys=OFF")
    src.executescript(PIPEPIPE_STREAMS)
    src.executescript(PIPEPIPE_PLAYLISTS)
    src.execute("""
        CREATE TABLE subscriptions (
            uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            service_id INTEGER NOT NULL,
            url TEXT, name TEXT, avatar_url TEXT,
            subscriber_count INTEGER, description TEXT,
            notification_mode INTEGER NOT NULL
        )
    """)
    src.execute("CREATE TABLE search_history (id INTEGER PRIMARY KEY, creation_date INTEGER, service_id INTEGER NOT NULL, search TEXT)")
    src.execute("""
        CREATE TABLE stream_history (
            stream_id INTEGER NOT NULL,
            access_date INTEGER NOT NULL,
            repeat_count INTEGER NOT NULL,
            PRIMARY KEY(stream_id, access_date)
        )
    """)
    src.execute("""
        CREATE TABLE stream_state (
            stream_id INTEGER NOT NULL,
            progress_time INTEGER NOT NULL,
            PRIMARY KEY(stream_id)
        )
    """)
    src.execute("""
        CREATE TABLE remote_playlists (
            uid INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
            service_id INTEGER NOT NULL, name TEXT, url TEXT,
            thumbnail_url TEXT, uploader TEXT,
            display_index INTEGER NOT NULL, stream_count INTEGER
        )
    """)
    return src


def newpipe_db():
    dst = sqlite3.connect(':memory:')
    dst.execute("PRAGMA foreign_keys=OFF")
    return dst


class TestStreamsConversion:

    def test_drops_is_paid_column(self):
        src = pipepipe_db()
        src.execute("""
            INSERT INTO streams VALUES
            (1, 0, 'url1', 'title1', 'video', 100, 'uploader1',
             NULL, NULL, 0, NULL, NULL, 0, 0)
        """)
        src.execute("""
            INSERT INTO streams VALUES
            (2, 0, 'url2', 'title2', 'audio', 200, 'uploader2',
             'http://up', 'http://thumb', 50, '2024-01-01', 1704067200, 0, 1)
        """)

        dst = newpipe_db()
        convert_database(src, dst)

        rows = dst.execute("SELECT * FROM streams ORDER BY uid").fetchall()
        assert len(rows) == 2

        cols = [desc[1] for desc in dst.execute("PRAGMA table_info(streams)")]
        assert 'is_paid' not in cols

        r1 = dst.execute("SELECT uid, url, title, duration FROM streams WHERE uid=1").fetchone()
        assert r1 == (1, 'url1', 'title1', 100)

        r2 = dst.execute("SELECT uid, uploader_url, thumbnail_url, view_count FROM streams WHERE uid=2").fetchone()
        assert r2 == (2, 'http://up', 'http://thumb', 50)


class TestPlaylistsConversion:

    def test_remaps_thumbnail_url_to_is_thumbnail_permanent(self):
        src = pipepipe_db()
        src.execute("INSERT INTO playlists (name, display_index, thumbnail_url) VALUES ('My Mix', 0, NULL)")
        src.execute("INSERT INTO playlists (name, display_index, thumbnail_url) VALUES ('Favorites', 1, 'http://thumb')")

        dst = newpipe_db()
        convert_database(src, dst)

        rows = dst.execute("SELECT * FROM playlists ORDER BY uid").fetchall()
        assert len(rows) == 2

        cols = [desc[1] for desc in dst.execute("PRAGMA table_info(playlists)")]
        assert 'thumbnail_url' not in cols
        assert 'is_thumbnail_permanent' in cols
        assert 'thumbnail_stream_id' in cols

        r1 = dst.execute("SELECT name, is_thumbnail_permanent, thumbnail_stream_id, display_index FROM playlists WHERE uid=1").fetchone()
        assert r1 == ('My Mix', 0, 0, 0)

        r2 = dst.execute("SELECT name, is_thumbnail_permanent, thumbnail_stream_id, display_index FROM playlists WHERE uid=2").fetchone()
        assert r2 == ('Favorites', 0, 0, 1)


class TestIdenticalTables:

    def test_subscriptions_copied_directly(self):
        src = pipepipe_db()
        src.execute("""
            INSERT INTO subscriptions VALUES
            (1, 0, 'https://youtube.com/channel/UC123', 'Channel Name',
             'http://avatar', 1000, 'A channel', 0)
        """)

        dst = newpipe_db()
        convert_database(src, dst)

        row = dst.execute("SELECT * FROM subscriptions").fetchone()
        assert row == (1, 0, 'https://youtube.com/channel/UC123', 'Channel Name',
                       'http://avatar', 1000, 'A channel', 0)

    def test_search_history_copied(self):
        src = pipepipe_db()
        src.execute("INSERT INTO search_history VALUES (1, 1704067200, 0, 'hello world')")

        dst = newpipe_db()
        convert_database(src, dst)

        row = dst.execute("SELECT * FROM search_history").fetchone()
        assert row == (1, 1704067200, 0, 'hello world')

    def test_stream_history_copied(self):
        src = pipepipe_db()
        src.execute("INSERT INTO stream_history VALUES (1, 1704067200, 3)")

        dst = newpipe_db()
        convert_database(src, dst)

        row = dst.execute("SELECT * FROM stream_history").fetchone()
        assert row == (1, 1704067200, 3)

    def test_stream_state_copied(self):
        src = pipepipe_db()
        src.execute("INSERT INTO stream_state VALUES (1, 45000)")

        dst = newpipe_db()
        convert_database(src, dst)

        row = dst.execute("SELECT * FROM stream_state").fetchone()
        assert row == (1, 45000)

    def test_remote_playlists_copied(self):
        src = pipepipe_db()
        src.execute("""
            INSERT INTO remote_playlists VALUES
            (1, 0, 'My Remote', 'https://url', 'http://thumb', 'Uploader', 0, 5)
        """)

        dst = newpipe_db()
        convert_database(src, dst)

        row = dst.execute("SELECT * FROM remote_playlists").fetchone()
        assert row == (1, 0, 'My Remote', 'https://url', 'http://thumb', 'Uploader', 0, 5)


class TestEmptyDatabase:

    def test_empty_pipepipe_produces_empty_newpipe(self):
        src = pipepipe_db()
        dst = newpipe_db()
        convert_database(src, dst)

        tables = [row[0] for row in dst.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        expected_tables = {
            'streams', 'playlists', 'subscriptions', 'search_history',
            'stream_history', 'stream_state', 'remote_playlists',
        }
        assert expected_tables.issubset(set(tables))


class TestIndices:

    def test_copies_unique_index_on_subscriptions(self):
        src = pipepipe_db()
        src.execute("CREATE UNIQUE INDEX index_subscriptions_service_id_url ON subscriptions (service_id, url)")
        src.execute("""
            INSERT INTO subscriptions VALUES
            (1, 0, 'url', 'Chan1', NULL, NULL, NULL, 0)
        """)
        dst = newpipe_db()
        convert_database(src, dst)

        indices = [
            row[1]
            for row in dst.execute("PRAGMA index_list(subscriptions)").fetchall()
            if not row[1].startswith('sqlite_auto')
        ]
        assert any('service_id_url' in idx for idx in indices)
        assert len(indices) > 0


class TestSequence:

    def test_copies_sequence_values(self):
        src = pipepipe_db()
        src.execute("INSERT INTO subscriptions VALUES (100, 0, 'url', 'name', NULL, NULL, NULL, 0)")
        dst = newpipe_db()
        convert_database(src, dst)

        rows = dst.execute("SELECT name, seq FROM sqlite_sequence WHERE name='subscriptions'").fetchall()
        assert len(rows) == 1
        assert rows[0][1] >= 100
