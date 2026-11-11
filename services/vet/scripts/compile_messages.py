"""Compile locale/*/LC_MESSAGES/django.po to .mo WITHOUT GNU gettext (handy on Windows).
Usage (from the project root):  python scripts/compile_messages.py"""
import ast, glob, struct


def parse_po(path):
    entries, mid, mstr, cur = {}, None, "", None

    def flush():
        if mid is not None and (mstr or mid == ""):
            entries[mid] = mstr

    for line in open(path, encoding="utf-8").read().splitlines():
        if line.startswith("msgid "):
            flush(); cur, mid, mstr = "id", ast.literal_eval(line[6:]), ""
        elif line.startswith("msgstr "):
            cur, mstr = "str", ast.literal_eval(line[7:])
        elif line.startswith('"'):
            part = ast.literal_eval(line)
            if cur == "id":
                mid += part
            else:
                mstr += part
    flush()
    return entries


def write_mo(entries, path):
    keys = sorted(entries)
    ids = strs = b""
    offs = []
    for k in keys:
        kb, vb = k.encode(), entries[k].encode()
        offs.append((len(ids), len(kb), len(strs), len(vb)))
        ids += kb + b"\0"; strs += vb + b"\0"
    n, keystart = len(keys), 7 * 4 + 16 * len(keys)
    valstart = keystart + len(ids)
    table = [x for o1, l1, o2, l2 in offs for x in (l1, o1 + keystart)] + [x for o1, l1, o2, l2 in offs for x in (l2, o2 + valstart)]
    out = struct.pack("Iiiiiii", 0x950412DE, 0, n, 28, 28 + n * 8, 0, 0) + struct.pack("%di" % len(table), *table) + ids + strs
    open(path, "wb").write(out)


for po in glob.glob("locale/*/LC_MESSAGES/django.po"):
    write_mo(parse_po(po), po[:-2] + "mo")
    print("compiled", po)
