#!/usr/bin/env python3
"""Find statements in PostgreSQL migrations that block a live table.

Usage: python3 lock_audit.py [--tx] [--json] file.sql|directory ...
       python3 lock_audit.py --self-test

Works on the SQL text only and never connects to a database. Lock modes, scans and
rewrites were measured on PostgreSQL 17 (pg_locks, relfilenode, pg_stat_get_xact_numscans).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

AE, SRE = "ACCESS EXCLUSIVE", "SHARE ROW EXCLUSIVE"
NAME = r'((?:"[^"]+"|[\w$]+)(?:\s*\.\s*(?:"[^"]+"|[\w$]+))*)'
VOLATILE = re.compile(r"(gen_random_uuid|uuid_generate_v\w+|uuidv[47]|random\w*|clock_timestamp|timeofday|nextval|"
                      r"gen_random_bytes)$")
NOT_VOLATILE = {"now", "transaction_timestamp", "statement_timestamp", "date_trunc", "timezone", "coalesce",
                "lower", "upper", "concat", "md5", "jsonb_build_object", "json_build_object",
                "jsonb_build_array", "to_char", "make_interval", "current_setting", "nullif", "round"}
SERIAL = re.compile(r"(small|big)?serial[248]?\b")
# changes that skip the rewrite for some source types (varchar(10) -> varchar(20)) but not for others
MAYBE_FREE = re.compile(r"(text|varchar|character varying|numeric|decimal|timestamptz|timestamp with time zone|citext)\b")


def split_sql(text: str) -> list[tuple[int, str]]:
    """[(line, statement)] with comments removed and string bodies blanked."""
    out: list[tuple[int, str]] = []
    buf: list[str] = []
    start, empty = 0, True  # position of the current statement; nothing in it yet
    i, n = 0, len(text)

    def line_at(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    def flush() -> None:
        nonlocal buf, empty
        s = " ".join("".join(buf).split())
        if s:
            out.append((line_at(start), s))
        buf, empty = [], True

    while i < n:
        c, two = text[i], text[i:i + 2]
        if two == "--" or (c == "\\" and empty):  # comment, or a psql \command line
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if two == "/*":  # PostgreSQL block comments nest
            depth, j = 1, i + 2
            while j < n and depth:
                if text[j:j + 2] == "/*":
                    depth, j = depth + 1, j + 2
                elif text[j:j + 2] == "*/":
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            if depth:
                raise ValueError(f"unterminated comment at line {line_at(i)}")
            buf.append(" ")
            i = j
            continue
        if empty and not c.isspace():
            start, empty = i, False
        if c in "'\"":
            escapes = c == "'" and re.search(r"(?<![\w$])[eE]$", "".join(buf[-2:]))
            j = i + 1
            while True:
                if j >= n:
                    raise ValueError(f"unterminated quote at line {line_at(i)}")
                if escapes and text[j] == "\\":
                    j += 2
                elif text[j] == c:
                    if text[j + 1:j + 2] != c:
                        break
                    j += 2
                else:
                    j += 1
            buf.append(text[i:j + 1] if c == '"' else "''")
            i = j + 1
            continue
        m = re.compile(r"\$(?:[A-Za-z_]\w*)?\$").match(text, i) if c == "$" else None
        if m and not (i and (text[i - 1].isalnum() or text[i - 1] == "_")):
            j = text.find(m.group(), m.end())
            if j < 0:
                raise ValueError(f"unterminated {m.group()} at line {line_at(i)}")
            buf.append("''")
            i = j + len(m.group())
            continue
        if c == ";":
            flush()
        else:
            buf.append(c)
        i += 1
    flush()
    return out


def split_top(s: str) -> list[str]:
    parts, depth, cur, quoted = [], 0, "", False
    for ch in s:
        quoted ^= ch == '"'
        if not quoted:
            depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0 and not quoted:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    return parts + [cur.strip()]


def ident(name: str) -> str:
    parts = [p.strip() for p in re.findall(r'"[^"]+"|[\w$]+', name)]
    parts = [p[1:-1] if p.startswith('"') else p.lower() for p in parts]
    return ".".join(parts[1:] if parts[0] == "public" and len(parts) > 1 else parts)


def audit(text: str, one_tx: bool = False) -> list[dict]:
    found: list[dict] = []
    new: set[str] = set()                       # created in this file: nobody else uses them yet
    checks: dict[tuple[str, str], str] = {}     # (table, constraint) -> column in CHECK (col IS NOT NULL)
    valid: set[tuple[str, str]] = set()
    in_tx = one_tx
    held: tuple[int, str, str] | None = None    # strongest blocking lock of the open transaction
    timeout = local_timeout = warned = False

    def add(level: str, rule: str, msg: str) -> None:
        found.append({"line": line, "level": level, "rule": rule, "message": msg})

    def lock(table: str, mode: str) -> None:
        nonlocal held, warned
        if table in new:
            return
        if not (timeout or local_timeout) and not warned:
            warned = True
            add("medium", "no-lock-timeout", f"waits for {mode} on {table} without lock_timeout; "
                                             "while it waits, later queries on the table queue behind it")
        if in_tx and (held is None or (mode == AE and held[2] != AE)):
            held = (line, table, mode)

    def slow(what: str) -> None:
        if held:
            add("high", "lock-held", f"{what} runs while line {held[0]} still holds {held[2]} on {held[1]}; "
                                     "commit first")

    for line, stmt in split_sql(text):
        s = re.sub(r'"[^"]*"|[^"]+', lambda m: m.group() if m.group()[0] == '"' else m.group().lower(), stmt)

        if re.match(r"(begin|start transaction)\b", s):
            in_tx = True
        elif re.match(r"(commit|end|rollback|abort)\b(?! to| prepared)", s):
            in_tx, held, local_timeout = one_tx, None, False
        elif m := re.match(r"set (local |session )?lock_timeout\s*(?:=|to)\s*(.+)", s):
            # string bodies are blanked, so '0' in quotes counts as a timeout
            on = m[2].strip() not in ("0", "default")
            if m[1] != "local ":
                timeout = on
            elif in_tx:
                local_timeout = on
            else:
                add("medium", "set-local-no-tx", "SET LOCAL has no effect outside a transaction")
        elif m := re.match(r"create (?:unlogged )?table (?:if not exists )?" + NAME, s):
            new.add(ident(m[1]))
            for ref in re.findall(r"\breferences " + NAME, s):
                lock(ident(ref), SRE)
        elif re.match(r"create (?:global |local )?temp", s):
            if m := re.search(r"table (?:if not exists )?" + NAME, s):
                new.add(ident(m[1]))
        elif m := re.match(r"create (?:unique )?index (concurrently )?(if not exists )?(?:.*? )??on (?:only )?" + NAME, s):
            table = ident(m[3])
            if table in new:
                if m[1] and in_tx:
                    add("high", "concurrently-in-tx", "CONCURRENTLY fails inside a transaction")
                continue
            if not m[1]:
                add("high", "index-blocks-writes", f"CREATE INDEX blocks writes to {table} until it is built; "
                                                   "use CONCURRENTLY")
                lock(table, "SHARE")
            else:
                if in_tx:
                    add("high", "concurrently-in-tx", "CONCURRENTLY fails inside a transaction")
                if m[2]:
                    add("medium", "invalid-index-skipped", "IF NOT EXISTS also skips an INVALID index left by "
                        "a failed build; DROP INDEX CONCURRENTLY IF EXISTS first")
        elif re.match(r"(drop index|reindex\b.*|refresh materialized view|alter table .* detach partition .*) ?concurrently", s):
            if in_tx and not s.startswith("refresh"):
                add("high", "concurrently-in-tx", "CONCURRENTLY fails inside a transaction")
        elif re.match(r"(reindex|cluster|refresh materialized view|vacuum (\([^)]*)?full)\b", s):
            what = re.match(r"reindex|cluster|refresh materialized view|vacuum", s)[0].upper()
            what += " FULL" if what == "VACUUM" else ""
            alt = {"REINDEX": "REINDEX ... CONCURRENTLY",
                   "REFRESH MATERIALIZED VIEW": "REFRESH ... CONCURRENTLY (needs a unique index)"}.get(
                       what, "an online tool such as pg_repack")
            add("high", "blocking-maintenance", f"{what} blocks the relation for its whole run; use {alt}")
        elif m := re.match(r"(?:drop table (?:if exists )?|truncate (?:table )?(?:only )?)(.+)", s):
            for t in split_top(m[1]):
                if n := re.match(NAME, t):
                    lock(ident(n[1]), AE)
        elif m := re.match(r"create (?:or replace )?(?:constraint )?trigger .*? on " + NAME, s):
            lock(ident(m[1]), SRE)
        elif s.startswith("drop index"):
            lock("the indexed table", AE)
        elif re.match(r"(update|delete|merge|with|insert into .* select|copy)\b", s):
            slow("data change")
        elif re.match(r"do\b", s):
            add("medium", "not-inspected", "DO block: SQL inside it was not checked")
        elif m := re.match(r"alter table (?:if exists )?(?:only )?" + NAME + r"\s*\*? (.+)", s):
            table = ident(m[1])
            for act in split_top(m[2]):
                alter(table, act, table in new, add, lock, slow, checks, valid)
    return found


def alter(table, act, is_new, add, lock, slow, checks, valid) -> None:
    not_valid = act.endswith("not valid")

    def bad(rule: str, msg: str) -> None:
        if not is_new:
            add("high", rule, msg)

    if m := re.match(r"validate constraint " + NAME, act):
        slow("VALIDATE scan")
        if col := checks.get((table, ident(m[1]))):
            valid.add((table, col))
        return
    if m := re.match(r"alter (?:column )?" + NAME + r" set statistics", act):
        return
    is_fk = re.match(r"add (?:constraint " + NAME + r" )?foreign key", act)
    if is_fk:
        if not not_valid:
            bad("constraint-scan", f"FOREIGN KEY checks every row of {table} while writes to both tables are "
                                   "blocked; add it NOT VALID, commit, then VALIDATE CONSTRAINT")
        lock(table, SRE)
        if ref := re.search(r"\breferences " + NAME, act):
            lock(ident(ref[1]), SRE)
        return

    if m := re.match(r"add (?:constraint " + NAME + r" )?(check|unique|primary key|exclude|not null)\b", act):
        kind = m[2].upper()
        if c := re.search(r"check \(+\s*" + NAME + r" is not null\s*\)+", act):
            if m[1]:
                checks[(table, ident(m[1]))] = ident(c[1])
            if not not_valid:
                valid.add((table, ident(c[1])))
        if kind in ("CHECK", "NOT NULL"):
            if not not_valid:
                bad("constraint-scan", f"{kind} reads all of {table} under {AE}; add it NOT VALID, commit, "
                                       "then VALIDATE CONSTRAINT")
        elif not re.search(r"\busing index\b", act):
            alt = ("" if kind == "EXCLUDE" else
                   "; CREATE UNIQUE INDEX CONCURRENTLY first, then ADD CONSTRAINT ... USING INDEX")
            bad("constraint-builds-index", f"{kind} builds its index under {AE}{alt}")
    elif re.match(r"add (?!constraint|partition)", act):
        m = re.match(r"add (?:column )?(?:if not exists )?" + NAME + r" (.+)", act)
        if m:
            add_column(table, ident(m[1]), m[2], bad, is_new, add)
        if ref := re.search(r"\breferences " + NAME, act):
            lock(ident(ref[1]), SRE)
    elif m := re.match(r"alter (?:column )?" + NAME + r" set not null", act):
        col = ident(m[1])
        if (table, col) not in valid:
            bad("not-null-scan", f"SET NOT NULL reads all of {table} under {AE} unless a validated "
                                 f"CHECK ({col} IS NOT NULL) already exists")
    elif m := re.match(r"alter (?:column )?" + NAME + r" (?:set data )?type (.+)", act):
        if MAYBE_FREE.match(m[2]) and " using " not in m[2]:
            if not is_new:
                add("medium", "type-change", f"TYPE {m[2]} rewrites {table} for some old types and not for "
                                             "others; compare relfilenode before and after on a copy")
        else:
            bad("rewrite", f"TYPE {m[2]} rewrites {table} and its indexes under {AE}")
    elif re.match(r"set (un)?logged", act):
        bad("rewrite", f"SET {act[4:].upper()} rewrites {table} under {AE}")
    elif m := re.match(r"drop constraint (?:if exists )?" + NAME, act):
        if col := checks.pop((table, ident(m[1])), None):
            valid.discard((table, col))
    lock(table, AE)


def add_column(table, col, spec, bad, is_new, add) -> None:
    default = re.search(r"\bdefault (.+?)(?= (?:not null|null|check|references|unique|primary key|constraint)\b|$)", spec)
    calls = re.findall(r"([\w$]+)\s*\(", re.sub(r"::\s*[\w ]+(\(\d+(,\s*\d+)?\))?", "", default[1])) if default else []
    calls = [c for c in calls if c not in NOT_VOLATILE]
    generated = re.search(r"generated .*? as (identity|\(.*\) stored)", spec)
    volatile = [c for c in calls if VOLATILE.match(c)]
    if SERIAL.match(spec) or generated or volatile:
        why = (f"default {volatile[0]}() differs per row" if volatile else
               "serial fills every row" if SERIAL.match(spec) else
               "identity fills every row" if generated[1] == "identity" else "STORED column is computed for every row")
        bad("rewrite", f"ADD COLUMN {col}: {why}, so {table} is rewritten under {AE}; add it without that, "
                       "then backfill in batches")
    elif calls and not is_new:
        add("medium", "maybe-rewrite", f"ADD COLUMN {col}: rewrites {table} if {calls[0]}() is VOLATILE, "
                                       "which is the default for CREATE FUNCTION")
    elif re.search(r"\b(not null|primary key)\b", spec) and (not default or default[1] == "null"):
        bad("not-null-no-default", f"ADD COLUMN {col} NOT NULL without a default fails if {table} has rows")
    if re.search(r"\b(unique|primary key)\b", spec):
        bad("constraint-builds-index", f"ADD COLUMN {col}: the inline unique constraint builds an index under {AE}")
    if re.search(r"\bcheck \(", spec):
        bad("constraint-scan", f"ADD COLUMN {col}: the inline CHECK reads all of {table} under {AE}")


def files_from(paths: list[str]) -> list[Path]:
    out: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            inside = sorted(p.rglob("*.sql"))
            if not inside:
                raise ValueError(f"error: {p}: no .sql files")
            out += inside
        else:
            out.append(p)
    return out


def self_test() -> int:
    import io
    assert _file_error(FileNotFoundError(2, "No such file or directory", "x"), out=io.StringIO()) == 2

    def r(sql: str, tx: bool = False) -> list[str]:
        return [f["rule"] for f in audit("set lock_timeout = '2s';" + sql, tx)]

    # Expected values: PostgreSQL 17.x, 1000-row table, relfilenode / numscans / pg_locks inside a
    # transaction. "rewrite" = relfilenode changed, "scan" = numscans went up, [] = neither.
    measured = {
        "alter table t add column z int": [],
        "alter table t add column z int default 5": [],
        "alter table t add column z int not null default 5": [],
        "alter table t add column z timestamptz default now()": [],
        "alter table t add column z text default current_user": [],
        "alter table t add column z uuid default gen_random_uuid()": ["rewrite"],
        "alter table t add column z uuid not null default uuid_generate_v4()": ["rewrite"],
        "alter table t add column z timestamptz default clock_timestamp()": ["rewrite"],
        "alter table t add column z int default (random()*10)::int": ["rewrite"],
        "alter table t add column z int default nextval('sq')": ["rewrite"],
        "alter table t add column z serial": ["rewrite"],
        "alter table t add column z int generated always as identity": ["rewrite"],
        "alter table t add column z int generated always as (a+1) stored": ["rewrite"],
        "alter table t add column z int references c(id)": [],
        "alter table t add column z int unique": ["constraint-builds-index"],
        "alter table t add column z int check (z>0)": ["constraint-scan"],
        "alter table t alter a set not null": ["not-null-scan"],
        "alter table t alter a set default 3": [],
        "alter table t add constraint k check (a>0)": ["constraint-scan"],
        "alter table t add constraint k check (a>0) not valid": [],
        "alter table t add constraint k foreign key (a) references c(id) not valid": [],
        "alter table t add constraint k unique (a)": ["constraint-builds-index"],
        "alter table t add constraint k unique using index tu": [],
        "alter table t validate constraint k0": [],
        "alter table t alter a type bigint": ["rewrite"],
        "alter table t alter v type varchar(20)": ["type-change"],  # free from varchar(10), rewrite from text
        "create index x on t(a)": ["index-blocks-writes"],
        "create index concurrently x on t(a)": [],
        "drop table child": [],
    }
    for sql, want in measured.items():
        assert r(sql) == want, (sql, r(sql), want)

    assert r("create index concurrently x on t(a)", tx=True) == ["concurrently-in-tx"]
    assert r("begin; create index concurrently x on t(a); commit; create index concurrently y on t(a)") \
        == ["concurrently-in-tx"]
    assert r("create unique index concurrently if not exists x on t(a)") == ["invalid-index-skipped"]
    # a table created in the same file is not in use yet; public.x and X are the same table
    assert r('create table Public.X (a int); create index on x (a); alter table "x" alter a set not null') == []
    # the NOT VALID / VALIDATE pair only helps when a commit separates it
    pair = "alter table t add constraint k check (a is not null) not valid;{} alter table t validate constraint k;"
    assert r(pair.format("")) == []
    assert r("begin;" + pair.format("")) == ["lock-held"]
    assert r("begin;" + pair.format("commit;begin;")) == []
    # a validated CHECK proves NOT NULL; dropping it first loses the proof
    assert r(pair.format("") + "alter table t alter column a set not null") == []
    assert r(pair.format("") + "alter table t drop constraint k; alter table t alter a set not null") == ["not-null-scan"]
    # several actions, comma inside parentheses and in a quoted name
    assert r('alter table t add column "a,b" numeric(8,2) default 0, alter column c set not null') == ["not-null-scan"]
    # comments, strings, dollar quotes and psql commands are not SQL
    assert r("-- create index x on t(a);\n/* a /* nested */ create index x on t(a); */ select 'create index x on t(a);';\n"
             "\\echo it's fine\ncreate function f() returns void as $b$ create index x on t(a); $b$ language sql") == []
    # lock_timeout
    rules = lambda sql, tx=False: [f["rule"] for f in audit(sql, tx)]
    assert rules("alter table t add column z int; alter table t add column y int") == ["no-lock-timeout"]
    assert rules("set local lock_timeout='2s'; alter table t add column z int") == ["set-local-no-tx", "no-lock-timeout"]
    assert rules("set local lock_timeout='2s'; alter table t add column z int", True) == []
    assert rules("set lock_timeout = 0; drop table t") == ["no-lock-timeout"]
    assert audit("\n\n-- c\nselect 1;\n\ncreate index x\n on t(a);")[0]["line"] == 6
    assert r("") == []
    for broken in ("select 'abc", "do $$ begin", "/* x"):
        try:
            audit(broken)
        except ValueError as e:
            assert "unterminated" in str(e) and "line 1" in str(e)
        else:
            raise AssertionError(f"accepted {broken!r}")
    print("self-test ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Find statements in PostgreSQL migrations that block a live table.")
    ap.add_argument("paths", nargs="*", metavar="file.sql|directory")
    ap.add_argument("--tx", action="store_true", help="the migration tool wraps each file in one transaction")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.paths:
        ap.error("give a .sql file or a directory")
    result = {}
    try:
        for f in files_from(a.paths):
            try:
                result[str(f)] = audit(f.read_text(encoding="utf-8-sig"), a.tx)
            except UnicodeDecodeError:
                raise ValueError(f"error: {f}: not a UTF-8 text file") from None
            except ValueError as e:
                raise ValueError(f"error: {f}: {e}") from None
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    total = sum(map(len, result.values()))
    if a.json:
        print(json.dumps(result, indent=2))
    else:
        for name, found in result.items():
            for x in found:
                print(f"{name}:{x['line']}: {x['level'].upper()} {x['rule']}: {x['message']}")
        print(f"{len(result)} file(s), {total} finding(s)")
    return 1 if total else 0


def _file_error(e: OSError, out=None) -> int:
    """One line `error: <file>: <reason>`; return exit code 2."""
    print(f"error: {getattr(e, 'filename', None) or e}: {e.strerror or e}",
          file=out if out is not None else sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as e:
        raise SystemExit(_file_error(e))
