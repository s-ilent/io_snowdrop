"""Compatibility entry point; implementation lives in the addon package."""
import sys
from io_snowdrop import sdf_browser_core as _impl

sys.modules[__name__] = _impl
