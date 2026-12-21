"""Allow CI Contract to run as a Python module."""

from ci_contract.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
