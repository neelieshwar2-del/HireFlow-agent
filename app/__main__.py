"""Allow running the HireFlow AI development server via `python -m app`."""

from __future__ import annotations

import os

from app import create_app


def main() -> None:
    """Start the Flask development server."""
    app = create_app()
    host = os.getenv("FLASK_HOST", "127.0.0.1")
    port = int(os.getenv("FLASK_PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "false").lower() in {"1", "true", "yes"}
    app.run(host=host, port=port, debug=debug)


if __name__ == "__main__":
    main()
