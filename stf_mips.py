"""Compatibility entry point; implementation lives in the addon package."""
import sys
from io_snowdrop import stf_mips as _impl

sys.modules[__name__] = _impl
