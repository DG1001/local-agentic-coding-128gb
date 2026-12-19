#!/usr/bin/env python3
"""Per-task counts of an opencode run, read from opencode's session database.

    python3 tools/opencode-counts.py <label> [<label> ...]

For every task directory under ~/bench2/runs/<label>/ this takes the most
recent top-level opencode session started in that directory, plus every
sub-agent session spawned from it, and prints one JSON object per task:

  turns            assistant messages (round trips to the model)
  tool_calls       tool parts, sub-agents included
  failed_calls     tool parts that ended in an error
  subagents        sub-agent sessions the model started itself
  output_tokens    as reported by the server; llama.cpp counts reasoning here
  reasoning_tokens as reported separately (vLLM with a reasoning parser)

Only sessions whose directory is a benchmark task are touched, and only
token counts and part types are read, never message text. The database is
opened read-only. opencode 2.x keeps its sessions in session_v2 and
session_message; older runs live in tables this script does not read.
"""
import json
import pathlib
import sqlite3
import sys

DB = pathlib.Path.home() / ".local/share/opencode/opencode.db"
RUNS = pathlib.Path.home() / "bench2/runs"


def sessions_for(con, directory):
    rows = con.execute(
        "select id, parent_id from session_v2 where directory = ? "
        "order by time_created", (directory,)).fetchall()
    roots = [i for i, p in rows if not p]
    if not roots:
        return []
    keep = {roots[-1]}
    grew = True
    while grew:
        grew = False
        for i, p in rows:
            if p in keep and i not in keep:
                keep.add(i)
                grew = True
    return sorted(keep)


def count(con, ids):
    c = dict(turns=0, tool_calls=0, failed_calls=0, subagents=len(ids) - 1,
             output_tokens=0, reasoning_tokens=0)
    for sid in ids:
        for (data,) in con.execute(
                "select data from session_message where session_id = ? "
                "and type = 'assistant'", (sid,)):
            d = json.loads(data)
            c["turns"] += 1
            t = d.get("tokens") or {}
            c["output_tokens"] += t.get("output", 0)
            c["reasoning_tokens"] += t.get("reasoning", 0)
            for part in d.get("content") or []:
                if part.get("type") != "tool":
                    continue
                c["tool_calls"] += 1
                if (part.get("state") or {}).get("status") == "error":
                    c["failed_calls"] += 1
    return c


def main():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    for label in sys.argv[1:]:
        for task in sorted(p for p in (RUNS / label).iterdir() if p.is_dir()):
            ids = sessions_for(con, str(task))
            row = {"label": label, "task": task.name, "sessions": len(ids)}
            row.update(count(con, ids) if ids else {})
            print(json.dumps(row))


if __name__ == "__main__":
    main()
