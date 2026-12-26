# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""What a cache read costs through its lane, against the real services (#1020).

Run with `uv run python scripts/bench_surface_lanes.py --help`. The logic is
`SurfaceLaneBenchmark`, composed by `SurfaceLaneBenchmarkCommand`.
"""

import sys

from vibey.bootstrap.engine.services.surface_lane_benchmark_command import (
    SurfaceLaneBenchmarkCommand,
)

# The script's entry guard, and its only module-level code.
if __name__ == "__main__":
    sys.exit(SurfaceLaneBenchmarkCommand().run(sys.argv[1:]))
