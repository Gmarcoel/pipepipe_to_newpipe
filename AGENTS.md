# pipepipe-to-newpipe

Converter that reads a PipePipe `.zip` database export and transforms it into a NewPipe-compatible `.zip`.

## Quick start

```bash
uv run main.py
```

All commands use `uv run` / `uv add`. Never use `pip` or `uv pip`.

## Conventions

- **Python 3.13.2** — enforced by `.python-version`
- **Modern type annotations** — use `dict`, `list`, `| None`; never `Dict`, `List`, `Optional`
- **No inline comments** — zero `#` comments in code
- **Test-driven development** — write tests before implementation. Tests go in `tests/`
- **Commit format** — `type(scope): message` (e.g. `feat(converter): implement subscription mapping`). Use `git add <files>` then `git commit`.
- **`docs/`** — `.md` documents and implementation details
- **`scripts/`** — thin bash wrappers that call `uv run tools/xxx.py --flags`. No flags at the script level.
- **`data/`** — example `.zip` files only; excluded from git via `.gitignore`

## Project structure

```
main.py                 # entrypoint
tools/                  # scripts/ references these
tests/                  # tests (TDD)
docs/                   # documentation
scripts/                # bash wrappers around uv run
```

## Package management

- Add deps: `uv add <package>`
- Run: `uv run <file.py>`
- Lockfile managed by `uv` automatically
