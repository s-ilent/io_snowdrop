"""Compatibility entry point; implementation lives in the addon package."""
import sys
from io_snowdrop import snowdrop_extract as _impl

if __name__ == '__main__':
    _impl.main()
else:
    sys.modules[__name__] = _impl
