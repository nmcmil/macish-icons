#!/bin/bash
# Quick launch script for Macish Icons
cd "$(dirname "$0")"
source venv/bin/activate
PYTHONPATH=src python -m macish_icons.main
