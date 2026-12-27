"""Launch the review app on this computer only."""

import argparse
from pathlib import Path

import uvicorn

from .dataset import DEFAULT_DATA
from .web import create_app


def main() -> None:
    parser = argparse.ArgumentParser(description="StreetTrace")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Local Turtle file")
    parser.add_argument("--port", type=int, default=8000, help="Local port (default 8000)")
    parser.add_argument("--osm", type=Path, help="Optional local Overpass JSON extract")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    print(f"Open http://127.0.0.1:{args.port}/ in your browser.", flush=True)
    try:
        app = create_app(args.data, args.osm)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
