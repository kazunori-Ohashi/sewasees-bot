import os
import tempfile


# Never let a developer's production .env direct tests into the VPS state path.
os.environ["STATE_DIR"] = tempfile.mkdtemp(prefix="sewasees-tests-")
