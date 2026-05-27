import json
import struct
from pathlib import Path
from typing import Any


def read_java_settings(path: str | Path) -> dict[str, Any]:
    data = Path(path).read_bytes()
    reader = _JavaReader(data)
    return reader.read_value()


def write_java_settings(settings: dict[str, Any], path: str | Path) -> None:
    buf = _JavaWriter()
    buf.write_map(settings)
    Path(path).write_bytes(buf.buffer)


def _read_fields(reader) -> list[tuple[int, str]]:
    fc = reader._read_ushort()
    fields: list[tuple[int, str]] = []
    for _ in range(fc):
        typ = reader._read_byte()
        flen = reader._read_ushort()
        fname = reader.data[reader.pos:reader.pos + flen].decode('utf-8')
        reader.pos += flen
        if chr(typ) == 'L':
            assert reader._read_byte() == 0x74
            tlen = reader._read_ushort()
            reader.pos += tlen
        fields.append((typ, fname))
    return fields


class _JavaReader:

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 4
        self.handles: list[Any] = []

    def _read_byte(self) -> int:
        v = self.data[self.pos]
        self.pos += 1
        return v

    def _read_ushort(self) -> int:
        v = struct.unpack('>H', self.data[self.pos:self.pos + 2])[0]
        self.pos += 2
        return v

    def _read_uint(self) -> int:
        v = struct.unpack('>I', self.data[self.pos:self.pos + 4])[0]
        self.pos += 4
        return v

    def _read_ulong(self) -> int:
        v = struct.unpack('>Q', self.data[self.pos:self.pos + 8])[0]
        self.pos += 8
        return v

    def _read_float(self) -> float:
        v = struct.unpack('>f', self.data[self.pos:self.pos + 4])[0]
        self.pos += 4
        return v

    def read_value(self) -> Any:
        tag = self._read_byte()

        if tag == 0x74:
            self.pos -= 1
            return self._read_string()

        if tag == 0x71:
            handle = self._read_uint()
            idx = handle - 0x7e0000
            return self.handles[idx]

        if tag == 0x73:
            classdesc = self._read_classdesc()
            instance_handle = len(self.handles)
            self.handles.append(None)
            val = self._read_classdata(classdesc)
            self.handles[instance_handle] = val
            return val

        if tag == 0x70:
            return None

        msg = f'Unexpected tag 0x{tag:02x} at offset {self.pos - 1}'
        raise ValueError(msg)

    def _read_classdesc(self) -> dict | None:
        tag = self._read_byte()

        if tag == 0x70:
            return None

        if tag == 0x71:
            handle = self._read_uint()
            idx = handle - 0x7e0000
            entry = self.handles[idx]
            if isinstance(entry, dict):
                return entry
            return entry

        if tag != 0x72:
            msg = f'Expected classdesc tag, got 0x{tag:02x}'
            raise ValueError(msg)

        classdesc_idx = len(self.handles)
        self.handles.append(None)

        name_len = self._read_ushort()
        class_name = self.data[self.pos:self.pos + name_len].decode('utf-8')
        self.pos += name_len
        self.pos += 8
        flags = self._read_byte()
        fields = _read_fields(self)
        assert self._read_byte() == 0x78

        superclass = self._read_classdesc()

        classdesc = {'name': class_name, 'fields': fields, 'flags': flags, 'superclass': superclass}
        self.handles[classdesc_idx] = classdesc
        return classdesc

    def _read_classdata(self, classdesc: dict | None) -> Any:
        if classdesc is None:
            return None

        name = classdesc['name']

        if name == 'java.lang.Boolean':
            return bool(self._read_byte())

        if name == 'java.lang.Integer':
            return self._read_uint()

        if name == 'java.lang.Long':
            return self._read_ulong()

        if name == 'java.lang.Float':
            return self._read_float()

        if name == 'java.util.HashMap':
            return self._read_hashmap()

        if name == 'java.util.HashSet':
            return self._read_hashset()

        if name == '[Ljava.lang.String;':
            return self._read_string_array()

        msg = f'Unknown class: {name}'
        raise ValueError(msg)

    def _read_hashmap(self) -> dict[str, Any]:
        self._read_float()
        self._read_uint()

        tag = self._read_byte()
        assert tag == 0x77
        blen = self._read_byte()
        assert blen == 8
        self._read_uint()
        size = self._read_uint()

        result: dict[str, Any] = {}
        for _ in range(size):
            key = self.read_value()
            val = self.read_value()
            result[key] = val

        return result

    def _read_string(self) -> str:
        assert self._read_byte() == 0x74
        length = self._read_ushort()
        s = self.data[self.pos:self.pos + length].decode('utf-8')
        self.pos += length
        self.handles.append(s)
        return s

    def _read_hashset(self) -> list[str]:
        tag = self._read_byte()
        assert tag == 0x77
        blen = self._read_byte()
        self._read_uint()
        if blen >= 8:
            self._read_float()
        size = self._read_uint()

        result: list[str] = []
        for _ in range(size):
            val = self.read_value()
            result.append(val)

        if self.pos < len(self.data) and self.data[self.pos] == 0x78:
            self.pos += 1

        return result

    def _read_string_array(self) -> list[str]:
        tag = self._read_byte()
        assert tag == 0x77
        blen = self._read_byte()
        assert blen == 4
        size = self._read_uint()

        result: list[str] = []
        for _ in range(size):
            val = self.read_value()
            result.append(val)

        return result


class _JavaWriter:

    def __init__(self) -> None:
        self.buffer = bytearray()

    def _write_byte(self, v: int) -> None:
        self.buffer.append(v)

    def _write_ushort(self, v: int) -> None:
        self.buffer.extend(struct.pack('>H', v))

    def _write_uint(self, v: int) -> None:
        self.buffer.extend(struct.pack('>I', v))

    def _write_ulong(self, v: int) -> None:
        self.buffer.extend(struct.pack('>Q', v))

    def _write_float(self, v: float) -> None:
        self.buffer.extend(struct.pack('>f', v))

    def _write_string(self, s: str) -> None:
        encoded = s.encode('utf-8')
        self._write_byte(0x74)
        self._write_ushort(len(encoded))
        self.buffer.extend(encoded)

    def write_map(self, m: dict[str, Any]) -> None:
        self.buffer.extend(b'\xac\xed\x00\x05')

        self._write_byte(0x73)
        self._write_byte(0x72)
        self._write_ushort(17)
        self.buffer.extend(b'java.util.HashMap')
        self.buffer.extend(b'\x05\x07\xda\xc1\xc3\x16\x60\xd1')
        self._write_byte(0x03)
        self._write_ushort(2)
        self._write_byte(ord('F'))
        self._write_ushort(10)
        self.buffer.extend(b'loadFactor')
        self._write_byte(ord('I'))
        self._write_ushort(9)
        self.buffer.extend(b'threshold')
        self._write_byte(0x78)
        self._write_byte(0x70)
        self._write_float(0.75)
        self._write_uint(96)

        self._write_byte(0x77)
        self._write_byte(8)
        self._write_uint(128)
        self._write_uint(len(m))

        for key, val in m.items():
            self._write_value(key)
            self._write_value(val)

    def _write_class_ref(self, class_name: str, suid: bytes, fields: list[tuple]) -> int:
        self._write_byte(0x72)
        encoded = class_name.encode('utf-8')
        self._write_ushort(len(encoded))
        self.buffer.extend(encoded)
        self.buffer.extend(suid)
        self._write_byte(0x02)
        self._write_ushort(len(fields))
        for ft, fname in fields:
            self._write_byte(ft)
            fenc = fname.encode('utf-8')
            self._write_ushort(len(fenc))
            self.buffer.extend(fenc)
        self._write_byte(0x78)
        self._write_byte(0x70)

        return 0

    def _write_value(self, val: Any) -> None:
        if val is None:
            self._write_byte(0x70)
            return

        if isinstance(val, bool):
            self._write_byte(0x73)
            self._write_class_ref(
                'java.lang.Boolean',
                b'\xcd\x20\x72\x80\xd5\x9c\xfa\xee',
                [(ord('Z'), 'value')],
            )
            self._write_byte(1 if val else 0)

        elif isinstance(val, int):
            self._write_byte(0x73)
            if -2147483648 <= val <= 4294967295:
                self._write_class_ref(
                    'java.lang.Integer',
                    b'\x12\xe2\xa0\xa4\xf4\x81\x07\x38',
                    [(ord('I'), 'value')],
                )
                self._write_uint(val)
            else:
                self._write_class_ref(
                    'java.lang.Long',
                    b'\x36\xca\xb6\x16\xae\x86\xf8\x07',
                    [(ord('J'), 'value')],
                )
                self._write_ulong(val)

        elif isinstance(val, float):
            self._write_byte(0x73)
            self._write_class_ref(
                'java.lang.Float',
                b'\xca\xc9\xa2\xa2\xbc\x9c\x04\x02',
                [(ord('F'), 'value')],
            )
            self._write_float(val)

        elif isinstance(val, str):
            self._write_string(val)

        elif isinstance(val, bytes):
            self._write_string(val.decode('utf-8'))

        elif isinstance(val, (set, list)):
            self._write_set(list(val))

        else:
            msg = f'Unsupported type: {type(val).__name__}'
            raise TypeError(msg)

    def _write_set(self, s: list[str]) -> None:
        self._write_byte(0x73)
        self._write_class_ref(
            'java.util.HashSet',
            b'\x44\xd1\x82\xb4\xf5\x34\x04\x00',
            [],
        )
        self._write_byte(0x77)
        self._write_byte(12)
        self._write_uint(16)
        self._write_float(0.75)
        self._write_uint(len(s))
        for item in s:
            self._write_value(item)


def convert_settings(
    pipepipe_path: str | Path,
    output_dir: str | Path,
) -> dict[str, Any]:
    pipepipe_settings = read_java_settings(pipepipe_path)
    newpipe_settings = {k: v for k, v in pipepipe_settings.items() if k in REFERENCE_KEYS}

    settings_path = Path(output_dir) / 'newpipe.settings'
    preferences_path = Path(output_dir) / 'preferences.json'

    write_java_settings(newpipe_settings, settings_path)

    with open(preferences_path, 'w') as f:
        json.dump(newpipe_settings, f, indent=2)

    return newpipe_settings


REFERENCE_KEYS = {
    'scale_to_square_image_in_notifications',
    'resume_on_audio_focus_gain',
    'use_inexact_seek_key',
    'tablet_mode',
    'show_age_restricted_content',
    'clear_queue_confirmation_key',
    'is_in_background',
    'popup_remember_size_pos_key',
    'auto_queue_key',
    'show_original_time_ago_key',
    'night_theme',
    'limit_mobile_data_usage',
    'enable_playback_state_lists',
    'enable_playback_resume',
    'file_replacement_character',
    'update_app_key',
    'default_resolution',
    'channel_tabs',
    'downloads_max_retry',
    'content_country',
    'show_next_video',
    'downloads_storage_ask',
    'default_popup_resolution',
    'show_higher_resolutions',
    'list_view_mode',
    'cross_network_downloads',
    'use_external_video_player',
    'show_comments',
    'allow_heap_dumping_key',
    'feed_fetch_channel_tabs',
    'show_thumbnail_key',
    'storage_use_saf',
    'feed_use_dedicated_fetch_method',
    'show_crash_the_player_key',
    'prefer_original_audio',
    'show_search_suggestions',
    'feed_update_threshold_key',
    'notification_colorize_key',
    'start_main_player_fullscreen_key',
    'youtube_restricted_mode_enabled',
    'file_rename_charset',
    'right_gesture_control',
    'enable_watch_history',
    'autoplay_key',
    'prefer_descriptive_audio',
    'ignore_hardware_media_buttons_key',
    'media_tunneling_device_blacklist_version',
    'content_language',
    'main_tabs_position',
    'image_quality_key',
    'enable_search_history',
    'minimize_on_exit_key',
    'show_meta_info',
    'allow_disposed_exceptions_key',
    'preferred_open_action_key',
    'theme',
    'use_external_audio_player',
    'default_video_format',
    'show_description',
    'last_used_preferences_version',
    'default_audio_format',
    'seekbar_preview_thumbnail_key',
    'left_gesture_control',
    'show_play_with_kodi',
    'seek_duration',
    'show_hold_to_append',
    'downloads_queue_limit',
    'feed_update_threshold_key',
}
