import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from tools.zip_converter import convert_zip


class TestFullConverter:

    def test_convert_zip_creates_expected_files(self, tmp_path):
        data_dir = Path(__file__).parent.parent / 'data'
        pipepipe_zip = data_dir / 'PipePipeData-20260527_145712.zip'
        output_zip = tmp_path / 'output.zip'

        convert_zip(pipepipe_zip, output_zip)

        assert output_zip.exists()

        with zipfile.ZipFile(output_zip) as z:
            names = z.namelist()
            assert 'newpipe.db' in names
            assert 'newpipe.settings' in names
            assert 'preferences.json' in names

    def test_convert_zip_preferences_json_matches_settings(self, tmp_path):
        data_dir = Path(__file__).parent.parent / 'data'
        pipepipe_zip = data_dir / 'PipePipeData-20260527_145712.zip'
        output_zip = tmp_path / 'output.zip'

        convert_zip(pipepipe_zip, output_zip)

        with zipfile.ZipFile(output_zip) as z:
            prefs = json.loads(z.read('preferences.json'))
            settings_bytes = z.read('newpipe.settings')

        tmp_settings = tmp_path / 'tmp.settings'
        tmp_settings.write_bytes(settings_bytes)

        from tools.settings_converter import read_java_settings
        settings = read_java_settings(tmp_settings)

        assert prefs == settings

    def test_convert_zip_contains_only_newpipe_keys(self, tmp_path):
        data_dir = Path(__file__).parent.parent / 'data'
        pipepipe_zip = data_dir / 'PipePipeData-20260527_145712.zip'
        output_zip = tmp_path / 'output.zip'

        from tools.settings_converter import read_java_settings

        pipepipe_zip_path = data_dir / 'PipePipeData-20260527_145712.zip'
        with zipfile.ZipFile(pipepipe_zip_path) as z:
            settings_bytes = z.read('newpipe.settings')
        tmp_src = tmp_path / 'src.settings'
        tmp_src.write_bytes(settings_bytes)
        pipepipe_settings = read_java_settings(tmp_src)

        convert_zip(pipepipe_zip, output_zip)

        with zipfile.ZipFile(output_zip) as z:
            settings_bytes = z.read('newpipe.settings')
        tmp_out = tmp_path / 'out.settings'
        tmp_out.write_bytes(settings_bytes)
        newpipe_settings = read_java_settings(tmp_out)

        for key in newpipe_settings:
            assert key in pipepipe_settings, f'Key {key} not in PipePipe settings'
            nv = newpipe_settings[key]
            pv = pipepipe_settings[key]
            assert nv == pv, f'Mismatch for {key}: {nv!r} vs {pv!r}'

    def test_convert_zip_db_has_no_is_paid_column(self, tmp_path):
        data_dir = Path(__file__).parent.parent / 'data'
        pipepipe_zip = data_dir / 'PipePipeData-20260527_145712.zip'
        output_zip = tmp_path / 'output.zip'

        convert_zip(pipepipe_zip, output_zip)

        with zipfile.ZipFile(output_zip) as z:
            db_bytes = z.read('newpipe.db')

        tmp_db = tmp_path / 'tmp.db'
        tmp_db.write_bytes(db_bytes)

        conn = sqlite3.connect(tmp_db)
        cols = [row[1] for row in conn.execute('PRAGMA table_info(streams)')]
        conn.close()

        assert 'is_paid' not in cols

    def test_convert_zip_db_remaps_playlists(self, tmp_path):
        data_dir = Path(__file__).parent.parent / 'data'
        pipepipe_zip = data_dir / 'PipePipeData-20260527_145712.zip'
        output_zip = tmp_path / 'output.zip'

        convert_zip(pipepipe_zip, output_zip)

        with zipfile.ZipFile(output_zip) as z:
            db_bytes = z.read('newpipe.db')

        tmp_db = tmp_path / 'tmp.db'
        tmp_db.write_bytes(db_bytes)

        conn = sqlite3.connect(tmp_db)
        cols = [row[1] for row in conn.execute('PRAGMA table_info(playlists)')]
        indices = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='playlists' AND name NOT LIKE 'sqlite_auto%'"
            ).fetchall()
        ]
        conn.close()

        assert 'thumbnail_url' not in cols
        assert 'is_thumbnail_permanent' in cols
        assert indices == [], f'playlists has unexpected indices: {indices}'

    def test_convert_zip_has_streams_unique_index(self, tmp_path):
        data_dir = Path(__file__).parent.parent / 'data'
        pipepipe_zip = data_dir / 'PipePipeData-20260527_145712.zip'
        output_zip = tmp_path / 'output.zip'

        convert_zip(pipepipe_zip, output_zip)

        with zipfile.ZipFile(output_zip) as z:
            db_bytes = z.read('newpipe.db')

        tmp_db = tmp_path / 'tmp.db'
        tmp_db.write_bytes(db_bytes)

        conn = sqlite3.connect(tmp_db)
        indices = conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='index' AND tbl_name='streams' AND name NOT LIKE 'sqlite_auto%'"
        ).fetchall()
        conn.close()

        names = [n for n, _ in indices]
        assert 'index_streams_service_id_url' in names
        sql = dict(indices)['index_streams_service_id_url']
        assert 'UNIQUE' in sql
