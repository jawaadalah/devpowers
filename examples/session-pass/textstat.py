#!/usr/bin/env python3
"""textstat - tiny CLI: count lines, words and characters in a text file."""
import sys


def count_lines(text):
    return len(text.splitlines())


def count_words(text):
    return len(text.split())


def count_chars(text):
    return len(text)


def main(argv):
    if len(argv) != 2:
        print("usage: textstat.py FILE")
        return 2
    with open(argv[1], encoding="utf-8") as fh:
        text = fh.read()
    print("lines: %d" % count_lines(text))
    print("words: %d" % count_words(text))
    print("chars: %d" % count_chars(text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
