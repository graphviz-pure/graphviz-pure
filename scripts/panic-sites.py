"""Reduce Cargo's JSON messages to the panic-site TSV in one pass."""

import collections
import json
import re
import sys

KINDS = {
    "clippy::unwrap_used": "unwrap",
    "clippy::expect_used": "expect",
    "clippy::indexing_slicing": "index",
    "clippy::arithmetic_side_effects": "arith",
}
BROKEN = {"E0602", "unknown_lints", "renamed_and_removed_lints"}
SOURCE = re.compile(r"^crates/graphviz-pure-(layout|geom)/src/(.*)$")


def count_sites(lines, errors):
    # A macro can report the same span twice. Two indexes on one line can
    # share a start position, so keep the end position and lint kind too.
    sites = collections.defaultdict(set)
    for line in lines:
        event = json.loads(line)
        if event.get("reason") != "compiler-message":
            continue
        message = event["message"]
        code = (message.get("code") or {}).get("code")
        if code in BROKEN:
            print(message["rendered"], file=errors)
        if code not in KINDS:
            continue
        for span in message["spans"]:
            if not span["is_primary"]:
                continue
            match = SOURCE.match(span["file_name"])
            if match:
                module = "/".join(match.groups())
                sites[module].add((KINDS[code], span["line_start"], span["column_start"],
                                   span["line_end"], span["column_end"]))
    print("module", *KINDS.values(), sep="\t")
    for module, spans in sorted(sites.items()):
        counts = collections.Counter(span[0] for span in spans)
        print(module, *(counts[k] for k in KINDS.values()), sep="\t")


if __name__ == "__main__":
    with open(sys.argv[1], "w", encoding="utf-8") as errors:
        count_sites(sys.stdin.buffer, errors)
