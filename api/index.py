import os
import sys

# Ensure project root directory is in python module search path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app import app

# Custom WSGI handler to handle Vercel zero-config rewrites cleanly
def handler(environ, start_response):
    # Retrieve original requested URL path from Vercel headers if available
    original_path = environ.get('HTTP_X_MATCHED_PATH') or environ.get('HTTP_X_REWRITTEN_PATH')
    if original_path and not original_path.startswith('/api'):
        environ['PATH_INFO'] = original_path.split('?')[0]
    return app(environ, start_response)

app = handler
