#!/usr/bin/env python3
"""Scan/re-tag an HTML file for translation work.

- tags translatable leaf blocks with data-i="N"
- tags translatable attributes (aria-label/alt/title/placeholder/content) with data-i-<attr>="aN"
- writes a worklist JSON  {units:[{i,tag,class,html}], attrs:[{i,attr,html}]}
"""
import json, re, sys

VOID = {"area","base","br","col","embed","hr","img","input","link","meta","source","track","wbr"}
RAW = {"script","style"}
BLOCK = {"html","body","div","p","ul","ol","li","table","thead","tbody","tfoot","tr","td","th",
         "section","header","footer","main","nav","figure","figcaption","h1","h2","h3","h4","h5","h6",
         "form","fieldset","select","option","blockquote","dl","dt","dd","article","aside","summary","details","svg","g","text"}
TAG_RE = re.compile(r"<!--.*?-->|<![^>]*>|<\?[^>]*>|</?([a-zA-Z][a-zA-Z0-9:-]*)([^>]*)>", re.S)
HANGUL = re.compile(r"[\uac00-\ud7a3]")
SKIP_TAGS = {"script","style","meta","link","br","hr","img","path","circle","rect","line","ellipse",
             "polygon","polyline","use","defs","stop","filter","clippath","mask","lineargradient",
             "radialgradient","pattern","symbol","tspan","style"}
UNIT_TAGS = {"p","h1","h2","h3","h4","h5","h6","li","td","th","figcaption","span","div","a","b",
             "strong","em","small","i","label","button","option","dd","dt","blockquote","cite","text",
             "title","summary"}
ATTRS = ["aria-label","alt","title","placeholder","content"]


class Node:
    __slots__ = ("tag","attrs","start","cstart","c_end","end","children","parent","raw_attrs")
    def __init__(self, tag, raw_attrs, start, cstart, parent):
        self.tag = tag; self.raw_attrs = raw_attrs; self.start = start; self.cstart = cstart
        self.c_end = None; self.end = None; self.children = []; self.parent = parent
        self.attrs = parse_attrs(raw_attrs)


def parse_attrs(s):
    out = {}
    for m in re.finditer(r"([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s\"'>]+))", s):
        v = m.group(3) if m.group(3) is not None else (m.group(4) if m.group(4) is not None else m.group(5))
        out[m.group(1).lower()] = v
    for m in re.finditer(r"\s([a-zA-Z_:][-a-zA-Z0-9_:.]*)(?=[\s>/]|$)", s):
        out.setdefault(m.group(1).lower(), "")
    return out


def parse(src):
    root = Node("#root", "", 0, 0, None)
    root.c_end = len(src); root.end = len(src)
    stack = [root]
    i = 0
    for m in TAG_RE.finditer(src):
        tag = (m.group(1) or "").lower()
        if not tag:
            continue
        raw = m.group(0)
        if raw.startswith("</"):
            for k in range(len(stack) - 1, 0, -1):
                if stack[k].tag == tag:
                    node = stack[k]
                    node.c_end = m.start(); node.end = m.end()
                    del stack[k:]
                    break
        else:
            parent = stack[-1]
            node = Node(tag, m.group(2) or "", m.start(), m.end(), parent)
            parent.children.append(node)
            if tag in VOID or raw.rstrip().endswith("/>"):
                node.c_end = node.end = m.end()
            else:
                stack.append(node)
    return root


def text_of(src, node):
    return src[node.cstart:(node.c_end if node.c_end is not None else len(src))]


def strip_tags(s):
    return re.sub(r"<[^>]*>", "", s)


def has_block_desc(node, src):
    for ch in node.children:
        if ch.tag in BLOCK:
            return True
        if has_block_desc(ch, src):
            return True
    return False


def walk(node, src, out, skip=False):
    for ch in node.children:
        if skip or ("data-noi18n" in ch.attrs) or ch.tag in SKIP_TAGS:
            continue
        if ch.tag in UNIT_TAGS and not has_block_desc(ch, src):
            inner = text_of(src, ch)
            plain = strip_tags(inner)
            if HANGUL.search(plain) and plain.strip():
                out.append(ch)
                continue
        walk(ch, src, out)


def all_nodes(node, out, skip=False):
    for ch in node.children:
        s = skip or ("data-noi18n" in ch.attrs)
        if not s:
            out.append(ch)
        all_nodes(ch, out, s)


def main():
    path = sys.argv[1]; outp = sys.argv[2]
    apply_ = "--apply" in sys.argv
    src = open(path, encoding="utf-8").read()
    root = parse(src)
    units = []
    walk(root, src, units)
    nodes = []
    all_nodes(root, nodes)
    attrs = []
    for n in nodes:
        if "data-noi18n" in n.attrs or n.tag in RAW:
            continue
        for a in ATTRS:
            v = n.attrs.get(a)
            if v and HANGUL.search(v) and ("data-i-" + a) not in n.attrs:
                attrs.append((n, a, v))

    edits = []
    records = []
    for i, node in enumerate(units, 1):
        records.append({"i": str(i), "tag": node.tag, "class": node.attrs.get("class", ""),
                        "html": text_of(src, node)})
        if "data-i" not in node.attrs:
            edits.append((node.cstart - len(node.raw_attrs) - 1, ' data-i="%d"' % i))
    arecords = []
    for j, (n, a, v) in enumerate(attrs, 1):
        key = "a%d" % j
        arecords.append({"i": key, "attr": a, "tag": n.tag, "html": v})
        if ("data-i-" + a) not in n.attrs:
            edits.append((n.cstart - len(n.raw_attrs) - 1, ' data-i-%s="%s"' % (a, key)))
    if apply_ and edits:
        edits.sort(reverse=True)
        buf = src
        for pos, s in edits:
            buf = buf[:pos] + s + buf[pos:]
        open(path, "w", encoding="utf-8").write(buf)
    json.dump({"units": records, "attrs": arecords}, open(outp, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    total = sum(len(strip_tags(r["html"])) for r in records)
    print(f"{path}: {len(records)} units ({total} chars) + {len(arecords)} attrs -> {outp}")


if __name__ == "__main__":
    main()
