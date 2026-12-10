"""Print the API's OpenAPI schema as JSON (for ``@yada/core``'s generated types): ``python -m yada.api.openapi``."""

import json
import sys

from yada.api.app import create_app

if __name__ == "__main__":
    json.dump(create_app().openapi(), sys.stdout, indent=2)
    sys.stdout.write("\n")
