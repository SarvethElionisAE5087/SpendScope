"""Adapters for outside systems (files, OCR, and later email and AI), behind small interfaces.

Business code depends on the interfaces only, so a provider can change and tests can use
fakes (docs/ARCHITECTURE.md §2, principle 6).
"""
