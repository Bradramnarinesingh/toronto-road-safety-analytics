"""Allow running via `python -m toronto_road_safety`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
