"""Command line for rh: ``rh run model.yaml --n 5000 --seed 1 --format md``."""

import argparse
import json
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="rh")
    sub = parser.add_subparsers(dest="verb", required=True)
    run = sub.add_parser("run", help="run a tradeoff-model/0.1 spec headless")
    run.add_argument("spec", help="path to a YAML or JSON spec")
    run.add_argument("--n", type=int, default=None, help="sample size")
    run.add_argument("--seed", type=int, default=None)
    run.add_argument("--format", choices=["md", "json"], default="md")
    args = parser.parse_args(argv)

    from rh.tradeoff import DFLT_N, DFLT_SEED, run as run_spec

    result = run_spec(
        args.spec,
        n=args.n if args.n is not None else DFLT_N,
        seed=args.seed if args.seed is not None else DFLT_SEED,
    )
    if args.format == "md":
        sys.stdout.write(result.to_markdown())
    else:
        print(json.dumps({
            "summary": result.summary(),
            "shares": result.shares(),
            "variance_shares": result.variance_shares(),
            "objectives": result.objectives(),
        }, indent=2))  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
