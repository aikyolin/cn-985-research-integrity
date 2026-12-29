"""Bounded local DOI metadata screening with resumable checkpoints.

Keep state outside the public repository. Completion means both metadata queries
returned complete responses, NOT that a paper has been cleared or reviewed.
"""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
import fcntl
from contextlib import contextmanager
from pathlib import Path
import os
import tempfile
import time

import crossref_lookup
import doi_queue

VERSION = 1
COOLDOWN_MINUTES = 30
MAX_COOLDOWN_MINUTES = 1440


def utcnow():
    return datetime.now(timezone.utc)


@contextmanager
def checkpoint_lock(path):
    """One cooperating process per private state; never overlap provider requests."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(path.name + ".lock")
    with lock_path.open("a", encoding="utf-8") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Checkpoint is already in use; no request made") from exc
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def load_state(path, *, allow_new=True):
    if not path.exists():
        if not allow_new:
            raise ValueError("Private checkpoint missing; recover it before requesting more DOIs. If this is genuinely a new queue, explicitly initialize.")
        return {"version": VERSION, "records": {}}
    st = json.loads(path.read_text(encoding="utf-8"))
    if st.get("version") != VERSION or not isinstance(st.get("records"), dict):
        raise ValueError("Unsupported checkpoint shape")
    for doi, row in st["records"].items():
        if doi_queue.normalize(doi) != doi or not isinstance(row, dict):
            raise ValueError("Invalid private checkpoint DOI key or row")
        result = row.get("latest_result")
        if not isinstance(result, dict) or result.get("doi") != doi:
            raise ValueError("Private checkpoint DOI/result mismatch")
        if row.get("status") not in ("metadata_complete", "metadata_incomplete"):
            raise ValueError("Invalid checkpoint status")
        if row["status"] == "metadata_complete" and not complete(result):
            raise ValueError("Checkpoint marks incomplete provider result complete")
        for key in ("last_checked", "retry_after"):
            value = row.get(key)
            if value is not None:
                parsed = datetime.fromisoformat(value)
                if parsed.tzinfo is None:
                    raise ValueError("Checkpoint datetime lacks timezone")
    retry = st.get("provider_retry_after")
    if retry is not None and datetime.fromisoformat(retry).tzinfo is None:
        raise ValueError("Provider cooldown datetime lacks timezone")
    return st


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".screen-", delete=False) as out:
        tmp = Path(out.name)
        try:
            json.dump(state, out, ensure_ascii=False, indent=2, sort_keys=True)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
            os.replace(tmp, path)
            # Persist the directory entry as well as the contents on POSIX.
            fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            tmp.unlink(missing_ok=True)


def complete(result):
    reverse = result.get("reverse", {})
    return (result.get("metadata", {}).get("status") == "retrieved"
            and reverse.get("status") == "complete_page"
            and reverse.get("unmatched") == 0)


def run(dois, state, path, limit, now=utcnow, screen=crossref_lookup.screen,
        sleep=time.sleep, interval=1.0):
    if not 1 <= limit <= 50 or interval < 1:
        raise ValueError("limit must be 1–50; interval at least one second")
    normalized = sorted({d for x in dois if (d := doi_queue.normalize(x))})
    stats = Counter(queue_size=len(normalized), previously_complete=0,
                    deferred=0, attempted=0, newly_complete=0, incomplete=0,
                    candidate_notices=0, not_attempted_budget=0)
    records = state["records"]
    stop_until = state.get("provider_retry_after")
    if stop_until and datetime.fromisoformat(stop_until) > now():
        stats["provider_cooldown_active"] = 1
        stats["deferred"] = len(normalized)
        stats["checkpoint_records"] = len(records)
        return {"status": "local_metadata_screen_only", "metrics": dict(stats),
                "limits": "Provider cooldown active; no requests made."}
    for index, doi in enumerate(normalized):
        old = records.get(doi, {})
        if old.get("status") == "metadata_complete":
            stats["previously_complete"] += 1
            continue
        if old.get("retry_after") and datetime.fromisoformat(old["retry_after"]) > now():
            stats["deferred"] += 1
            continue
        if stats["attempted"] >= limit:
            stats["not_attempted_budget"] += 1
            continue
        if stats["attempted"]:
            sleep(interval)
        result = screen(doi)
        if result.get("doi") != doi:
            raise ValueError("Unexpected DOI result")
        finished = now()
        attempts = old.get("attempts", 0) + 1
        done = complete(result)
        retry = None if done else (finished + timedelta(minutes=min(
            MAX_COOLDOWN_MINUTES, COOLDOWN_MINUTES * 2 ** min(attempts - 1, 6)
        ))).isoformat()
        records[doi] = {"status": "metadata_complete" if done else "metadata_incomplete",
                        "attempts": attempts, "last_checked": finished.isoformat(),
                        "retry_after": retry, "latest_result": result}
        # HTTP 429 applies to the provider, not merely the DOI that failed.
        if any(result.get(key, {}).get("http_status") == 429
               for key in ("metadata", "reverse")):
            candidate = finished + timedelta(minutes=COOLDOWN_MINUTES)
            for key in ("metadata", "reverse"):
                raw = result.get(key, {}).get("retry_after_seconds")
                if type(raw) is int and raw >= 0:
                    candidate = max(candidate, finished + timedelta(seconds=raw))
            state["provider_retry_after"] = candidate.isoformat()
        save_state(path, state)
        stats["attempted"] += 1
        stats["newly_complete" if done else "incomplete"] += 1
        stats["candidate_notices"] += len(result.get("reverse", {}).get("notice_candidates", []))
        # HTTP errors are reported as incomplete by the lookup helper. Avoid
        # hammering a potentially throttled source after an unsuccessful request.
        if result.get("metadata", {}).get("status") != "retrieved" or result.get("reverse", {}).get("status") == "lookup_incomplete":
            stats["stopped_after_lookup_failure"] = 1
            stats["unvisited_after_stop"] = len(normalized) - index - 1
            break
    stats["checkpoint_records"] = len(records)
    return {"status": "local_metadata_screen_only", "metrics": dict(stats),
            "limits": "Incomplete/no notices is not proof of absence; no assessment of research quality."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("shards", type=Path)
    parser.add_argument("--state", type=Path, required=True, help="Private local JSON checkpoint outside repo")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--initialize-new-state", action="store_true",
                        help="Explicitly allow creating a checkpoint, only for a verified new queue")
    args = parser.parse_args()
    if not 1 <= args.limit <= 50:
        parser.error("limit must be 1–50")
    root = Path(__file__).resolve().parents[1]
    if args.state.resolve().is_relative_to(root):
        parser.error("checkpoint must be outside repository")
    queue = doi_queue.queue(args.shards)
    # Lock covers load, provider cooldown decision, all network calls and writes.
    # Every invocation must reuse the same private checkpoint. Another state path
    # or a different batch tool is not serialized by this lock.
    try:
        with checkpoint_lock(args.state.resolve()):
            if args.initialize_new_state and args.state.exists():
                raise ValueError("Initialization refused: checkpoint already exists")
            st = load_state(args.state, allow_new=args.initialize_new_state)
            if args.initialize_new_state:
                save_state(args.state, st)
            result = run(queue["dois"], st, args.state, args.limit)
    except (RuntimeError, ValueError) as exc:
        parser.exit(2, str(exc) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
