import argparse

from .run import study, verify_run


def main():
    parser = argparse.ArgumentParser(description="Immutable M5 market-regime diagnostics; no ETF performance")
    parser.add_argument("--out")
    parser.add_argument("--acquisition", default="research/market_regime/acquisition/20261125T160709Z")
    parser.add_argument("--tests", default="research/market_regime/acquisition/20261125T160709Z/acceptance_tests.txt")
    parser.add_argument("--start", default="2000-01-01")
    parser.add_argument("--end")
    parser.add_argument("--run-id")
    parser.add_argument("--verify", help="Verify an existing sealed run instead of generating one")
    args = parser.parse_args()
    if args.verify:
        verify_run(args.verify)
        print("Manifest and all artifact hashes match")
    else:
        study(args.out, acquisition=args.acquisition, tests=args.tests, start=args.start,
              end=args.end, run_id=args.run_id)


if __name__ == "__main__":
    main()
