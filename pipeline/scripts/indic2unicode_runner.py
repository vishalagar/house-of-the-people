"""Line protocol around the locally installed indic2unicode (GPLv3) Aryan2 converter.

Runs as a separate process so the GPL code is never imported into the pipeline: reads one JSON
string per line on stdin, writes the converted JSON string per line on stdout.
Usage: python scripts/indic2unicode_runner.py <vendor dir>
"""
import json
import logging
import sys

if __name__ == "__main__":
    sys.path.insert(0, sys.argv[1])
    logging.disable(logging.CRITICAL)
    from indic2unicode.fonts.aryan2 import Aryan2

    converter = Aryan2()
    for line in sys.stdin:
        sys.stdout.write(json.dumps(converter.to_unicode(json.loads(line)), ensure_ascii=False))
        sys.stdout.write("\n")
        sys.stdout.flush()
