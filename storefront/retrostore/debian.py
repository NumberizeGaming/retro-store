"""Just enough of the Debian formats: control stanzas and version ordering."""
import re
from functools import lru_cache

NAME_RE = re.compile(r"[a-z0-9][a-z0-9+.\-]*\Z")


def parse_stanzas(text):
    """Yield each stanza of a Packages file as a dict."""
    for block in re.split(r"\n[ \t]*\n", text):
        stanza, key = {}, None
        for line in block.split("\n"):
            if line[:1] in (" ", "\t"):
                if key:
                    stanza[key] += "\n" + line
            elif ":" in line:
                key, _, value = line.partition(":")
                stanza[key] = value.strip()
        if "Package" in stanza and "Version" in stanza:
            yield stanza


def _char_order(char):
    # '~' sorts before everything, even the end of the string; letters sort
    # before every other character.
    if char == "~":
        return -1
    return ord(char) if char.isalpha() else ord(char) + 256


def _part_key(text):
    key = []
    for non_digits, digits in re.findall(r"(\D*)(\d*)", text):
        if non_digits or digits:
            # The 0 stands for "end of text": above '~', below anything else.
            key.append((tuple(map(_char_order, non_digits)) + (0,), int(digits or 0)))
    key.append(((0,), 0))
    return tuple(key)


@lru_cache(maxsize=None)
def version_key(version):
    """Sort key with the same ordering as `dpkg --compare-versions`."""
    epoch, colon, rest = version.partition(":")
    if not colon:
        epoch, rest = "0", version
    upstream, _, revision = rest.rpartition("-") if "-" in rest else (rest, "", "")
    # Policy: no revision means the same as revision 0.
    return int(epoch), _part_key(upstream), _part_key(revision or "0")


def description_blocks(text):
    """Split an extended description into ('p', text) and ('pre', text) blocks.

    Policy 5.6.13: one leading space is a paragraph line, two or more is
    verbatim, and " ." is a blank line.
    """
    blocks = []
    for line in text.split("\n"):
        line = line.rstrip()
        if line in (" .", ""):
            blocks.append(None)
            continue
        kind = "pre" if line.startswith(("  ", " \t")) else "p"
        # Bullets written with one space are common in this era; keep them apart.
        if kind == "p" and re.match(r" [*\-o] ", line):
            kind = "pre"
        body = line[1:]
        if blocks and blocks[-1] and blocks[-1][0] == kind:
            blocks[-1][1].append(body)
        else:
            blocks.append((kind, [body]))
    return [(k, (" " if k == "p" else "\n").join(b)) for k, b in filter(None, blocks)]
