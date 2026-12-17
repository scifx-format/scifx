# -*- coding: utf-8 -*-
"""scifx -- say what a thing is, and how you know.

A small toolkit for writing and checking records about physical things.
Nothing here requires a server, an account, or anything of ours to keep
existing.
"""
__version__ = "0.1.1"

from .validate import (                                    # noqa: F401
    Finding, validate_path, validate_record, validate_definition,
)
from .ids import parse, absolute, relative, is_definition  # noqa: F401
from .hashes import seal, check_seal, fingerprint          # noqa: F401
from . import ledger, rel                                  # noqa: F401
