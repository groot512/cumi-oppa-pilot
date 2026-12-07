#!/usr/bin/env python3
"""Insert data-ko attributes into a page that already uses data-id/data-en pairs."""
import json, re, sys

page, mapfile = sys.argv[1], sys.argv[2]
M = json.load(open(mapfile, encoding="utf-8"))
src = open(page, encoding="utf-8").read()
missing = set()

def esc(s):
    return s.replace("&", "&amp;").replace('"', "&quot;")

def add_ko(m):
    tag, val = m.group(0), m.group(1)
    if "data-ko=" in tag:
        return tag
    ko = M.get(val) or M.get(unesc(val))
    if ko is None:
        missing.add(val)
        return tag
    return tag.replace(' data-id="%s"' % val, ' data-ko="%s" data-id="%s"' % (esc(ko), val), 1)

def unesc(s):
    return s.replace("&amp;", "&").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")

# data-id="..."
src = re.sub(r'<[^>]*\sdata-id="([^"]*)"[^>]*>', add_ko, src)
# placeholders: data-ph-id="..."  -> data-ph-ko
PH = {
 "Nama kamu": "이름",
 "08xx xxxx xxxx": "08xx xxxx xxxx",
 "Nama lengkap": "성명",
 "PT / Mall / Brand": "PT / 몰 / 브랜드",
 "nama@perusahaan.com": "name@company.com",
 "Ceritakan singkat: lokasi, kapasitas, atau produk.": "간단히 알려 주세요: 위치, 규모, 제품.",
}
def add_ph(m):
    tag, val = m.group(0), m.group(1)
    if "data-ph-ko=" in tag:
        return tag
    ko = PH.get(val)
    if ko is None:
        missing.add("ph:" + val); return tag
    return tag.replace(' data-ph-id="%s"' % val, ' data-ph-ko="%s" data-ph-id="%s"' % (esc(ko), val), 1)
src = re.sub(r'<[^>]*\sdata-ph-id="([^"]*)"[^>]*>', add_ph, src)

open(page, "w", encoding="utf-8").write(src)
print("missing:", sorted(missing))
print("data-ko count:", len(re.findall(r'data-ko="', src)), "data-id count:", len(re.findall(r'data-id="', src)))
