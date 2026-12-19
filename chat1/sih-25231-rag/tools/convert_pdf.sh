#!/bin/bash
# Simple helper to convert PDF pages to images using pdftoppm (poppler)
if [ -z "$1" ]; then
  echo "Usage: $0 path/to/file.pdf"
  exit 1
fi
pdftoppm "$1" "${1%.*}" -png
