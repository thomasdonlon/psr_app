"""WSGI entry point for the compiled, read-only public catalog.

Configure PSR_TIMING_INVENTORY before loading catalog_wsgi:application.
Release, archive, lineage and correlation options use the existing environment
configuration. Import verifies configured inputs and never starts a web server.
"""
from app import create_catalog_app

application = create_catalog_app()
