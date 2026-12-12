
import os
import sys
from urllib.parse import parse_qsl, urlencode

root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app import app as flask_app


def handler(environ, start_response):
    query_params = parse_qsl(
        environ.get("QUERY_STRING", ""),
        keep_blank_values=True
    )

    original_path = None
    remaining_params = []

    for key, value in query_params:
        if key == "original_path" and original_path is None:
            original_path = value
        else:
            remaining_params.append((key, value))

    if original_path:
        environ["PATH_INFO"] = original_path

    environ["QUERY_STRING"] = urlencode(remaining_params)

    return flask_app(environ, start_response)


app = handler
