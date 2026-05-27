import json

from tools.settings_converter import read_java_settings, write_java_settings


class TestReadJavaSettings:

    def test_reads_newpipe_settings(self):
        import pathlib
        data_dir = pathlib.Path(__file__).parent.parent / 'data'
        settings_path = data_dir / '_explore' / 'newpipe' / 'newpipe.settings'
        result = read_java_settings(settings_path)

        assert isinstance(result, dict)
        assert len(result) > 0
        assert 'scale_to_square_image_in_notifications' in result
        assert result['scale_to_square_image_in_notifications'] is False
        assert result['resume_on_audio_focus_gain'] is False
        assert result['tablet_mode'] == 'auto'
        assert result['night_theme'] == 'dark_theme'
        assert result['autoplay_key'] == 'autoplay_wifi_key'

    def test_boolean_values_parsed_correctly(self):
        import pathlib
        data_dir = pathlib.Path(__file__).parent.parent / 'data'
        settings_path = data_dir / '_explore' / 'newpipe' / 'newpipe.settings'
        result = read_java_settings(settings_path)

        bool_keys = [k for k, v in result.items() if isinstance(v, bool)]
        assert 'show_comments' in bool_keys
        assert result['show_comments'] is True
        assert 'show_description' in bool_keys
        assert result['show_description'] is True

    def test_integer_values_parsed_correctly(self):
        import pathlib
        data_dir = pathlib.Path(__file__).parent.parent / 'data'
        settings_path = data_dir / '_explore' / 'newpipe' / 'newpipe.settings'
        result = read_java_settings(settings_path)

        int_keys = [k for k, v in result.items() if isinstance(v, int)]
        assert 'last_used_preferences_version' in int_keys
        assert result['last_used_preferences_version'] == 8
        assert 'media_tunneling_device_blacklist_version' in int_keys

    def test_matches_preferences_json(self):
        import pathlib
        data_dir = pathlib.Path(__file__).parent.parent / 'data'
        settings_path = data_dir / '_explore' / 'newpipe' / 'newpipe.settings'

        with open(data_dir / '_explore' / 'newpipe' / 'preferences.json') as f:
            expected = json.load(f)

        result = read_java_settings(settings_path)

        for key, val in expected.items():
            assert key in result, f'Missing key: {key}'
            rv = result[key]
            assert rv == val, f'Mismatch for {key}: expected {val!r}, got {rv!r}'


class TestWriteJavaSettings:

    def test_roundtrip(self, tmp_path):
        import pathlib
        data_dir = pathlib.Path(__file__).parent.parent / 'data'
        source_path = data_dir / '_explore' / 'newpipe' / 'newpipe.settings'

        original = read_java_settings(source_path)

        out_path = tmp_path / 'roundtrip.settings'
        write_java_settings(original, out_path)

        reloaded = read_java_settings(out_path)

        assert reloaded == original

    def test_write_newpipe_compatible_subset(self, tmp_path):
        import pathlib
        data_dir = pathlib.Path(__file__).parent.parent / 'data'
        source_path = data_dir / '_explore' / 'newpipe' / 'newpipe.settings'
        pipepipe_path = data_dir / '_explore' / 'pipepipe' / 'newpipe.settings'

        newpipe_settings = read_java_settings(source_path)
        pipepipe_settings = read_java_settings(pipepipe_path)

        filtered = {k: v for k, v in pipepipe_settings.items() if k in newpipe_settings}

        out_path = tmp_path / 'filtered.settings'
        write_java_settings(filtered, out_path)

        reloaded = read_java_settings(out_path)
        assert reloaded == filtered
