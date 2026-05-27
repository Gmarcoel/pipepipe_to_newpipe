# pipepipe-to-newpipe

i got tired of waiting for pipepipe to update and wanted to migrate to newpipe.
there was no tool. so i vibecoded this in a couple hours. it works for me.

zero dependencies. just python 3.13+ and the standard library.

## why

pipepipe exports a `.zip` with a `newpipe.db` (sqlite) and `newpipe.settings` (java serialization).
newpipe expects the same `.zip` structure but with slightly different schemas.
this tool bridges that gap.

## run it

```bash
uv run main.py PipePipeData-20260527_145712.zip output.zip
```

requirements: python 3.13+, `uv` (or just `python` if you prefer).

output is a `.zip` with three files you can import into newpipe:
- `newpipe.db` — your subscriptions, streams, history, everything
- `newpipe.settings` — java-serialized settings
- `preferences.json` — same settings, human-readable

## how it works

**database**: both apps use sqlite with almost the same schema.
pipepipe has an extra `is_paid` column on `streams`, and uses `thumbnail_url` on `playlists`
where newpipe expects `is_thumbnail_permanent` + `thumbnail_stream_id`.
everything else is a straight copy — tables, indices, sequences.

**settings**: java serialization is a binary format (magic bytes `AC ED 00 05`).
there's no python library for it, so i wrote a reader and a writer from scratch.
it handles the common types: `HashMap`, `Boolean`, `Integer`, `Long`, `Float`,
`String`, `HashSet`, and string arrays. the writer always emits fresh class
descriptors (no back-references) — less compact, but correct.

the one tricky part: java assigns classdesc handles *before* instance handles
in the serialization stream. if your own parser gets this backwards,
back-references to booleans start returning class descriptors instead of values.
ask me how i know.

## test

```bash
uv run pytest
```

## files

```
main.py                   # cli entry point
tools/
  db_converter.py          # sqlite schema conversion
  settings_converter.py    # java serialization reader/writer
  zip_converter.py         # orchestrates the whole thing
tests/
scripts/convert.sh         # thin wrapper around `uv run main.py`
```

## license

do whatever you want with it.
