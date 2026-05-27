import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from tools.db_converter import convert_database
from tools.settings_converter import convert_settings, REFERENCE_KEYS, read_java_settings, write_java_settings


def convert_zip(pipepipe_zip: str | Path, output_zip: str | Path) -> None:
    pipepipe_zip = Path(pipepipe_zip)
    output_zip = Path(output_zip)

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        with zipfile.ZipFile(pipepipe_zip) as zin:
            db_path = tmp / 'pipepipe.db'
            settings_path = tmp / 'pipepipe.settings'
            with zin.open('newpipe.db') as f:
                db_path.write_bytes(f.read())
            with zin.open('newpipe.settings') as f:
                settings_path.write_bytes(f.read())

        newpipe_db_path = tmp / 'newpipe.db'
        src_conn = sqlite3.connect(db_path)
        dst_conn = sqlite3.connect(newpipe_db_path)
        try:
            convert_database(src_conn, dst_conn)
            dst_conn.commit()
        finally:
            src_conn.close()
            dst_conn.close()

        convert_settings(settings_path, tmp)

        with zipfile.ZipFile(output_zip, 'w', zipfile.ZIP_DEFLATED) as zout:
            zout.write(newpipe_db_path, 'newpipe.db')
            zout.write(tmp / 'newpipe.settings', 'newpipe.settings')
            zout.write(tmp / 'preferences.json', 'preferences.json')
