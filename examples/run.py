"""Submit a recipe through the normal job manager."""

import sys
from nwp_workstation.cli import main

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python examples/run.py RECIPE INPUT_DIRECTORY")
    sys.argv[1:] = ["run", sys.argv[1], "--inputs", sys.argv[2]]
    main()
