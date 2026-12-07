import json, re, sys
page = sys.argv[1]; out = sys.argv[2]
s = open(page, encoding="utf-8").read()
vals = []
for m in re.finditer(r'data-label="([^"]*)"', s):
    v = m.group(1)
    if re.search(r'[\uac00-\ud7a3]', v) and v not in vals:
        vals.append(v)
ids = {v: "L%d" % (i+1) for i, v in enumerate(vals)}
def repl(m):
    tag = m.group(0)
    v = m.group(1)
    if v not in ids or "data-i-data-label=" in tag:
        return tag
    return tag[:-1] + ' data-i-data-label="%s">' % ids[v]
s = re.sub(r'<[^>]*\sdata-label="([^"]*)"[^>]*>', repl, s)
open(page, "w", encoding="utf-8").write(s)
json.dump({ids[v]: v for v in vals}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(page, len(vals), "labels ->", out)
