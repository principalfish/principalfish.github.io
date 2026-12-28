import re, sys, zlib
data = open(sys.argv[1], "rb").read()
out = []
for m in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
    try: s = zlib.decompress(m.group(1))
    except Exception: continue
    if b"BT" not in s: continue
    line = []
    for t in re.finditer(rb"\[(.*?)\]\s*TJ|\((.*?)\)\s*Tj|(T\*|Td|TD|Tm|ET)", s, re.S):
        if t.group(3):
            if line: out.append("".join(line)); line = []
            continue
        chunk = t.group(1) if t.group(1) is not None else b"(" + t.group(2) + b")"
        txt = b"".join(re.findall(rb"\((.*?)(?<!\\)\)", chunk, re.S))
        hexes = re.findall(rb"<([0-9A-Fa-f]+)>", chunk)
        line.append(txt.decode("latin1") + ("".join("<%s>" % h.decode() for h in hexes) if hexes and not txt else "") + " ")
    if line: out.append("".join(line))
print("\n".join(out))
