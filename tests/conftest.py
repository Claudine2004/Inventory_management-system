import atexit
import os
import tempfile

_test_directory = tempfile.TemporaryDirectory(prefix='ims-pytest-')
os.environ['IMS_DATABASE'] = os.path.join(_test_directory.name, 'test.db')
atexit.register(_test_directory.cleanup)
