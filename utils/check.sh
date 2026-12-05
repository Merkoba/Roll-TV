#!/usr/bin/env bash
cd rolltv
ruff format && python ../utils/blanks.py *.py && ruff check &&
mypy --strict --strict --strict main.py