"""CLI: python -m gridtrust.ingest --mode overlay --sample <kmz> --out data/lake/gold/network.

Relative paths are resolved from the repo root, whatever the cwd.
"""

import argparse

from gridtrust.ingest.build import MODES, build_network, counts, repo_path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m gridtrust.ingest", description=__doc__)
    ap.add_argument("--mode", choices=MODES, default="overlay")
    ap.add_argument("--sample", default="data/raw/ppc_sample/Retea_JT_PTAB_7812.kmz")
    ap.add_argument("--fixture", default="data/fixtures/mini")
    ap.add_argument("--out", default="data/lake/gold/network")
    ap.add_argument("--mapping", default="config/sample_mapping.yaml")
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args(argv)
    used = build_network(a.mode, a.sample, a.fixture, a.out, a.mapping, a.seed)
    out = repo_path(a.out)
    print(f"mode={used} out={out}")
    for group, c in counts(out).items():
        print(f"{group}: " + ", ".join(f"{k}={v}" for k, v in sorted(c.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
