"""Root conftest: add src/handlers/ to sys.path so imports work as in Lambda."""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src', 'handlers'))
