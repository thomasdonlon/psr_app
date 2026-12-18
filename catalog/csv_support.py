"""Read compiled CSVs whose source-provenance fields can exceed Python's default."""
import csv
import sys


def dict_reader(stream, **kwargs):
    limit = sys.maxsize
    while True:
        try:
            csv.field_size_limit(limit)
            break
        except OverflowError:
            limit //= 10
    return csv.DictReader(stream, **kwargs)
