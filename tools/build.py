#!/usr/bin/env python3
"""Merge translation batches and inject the i18n dictionary + runtime into a page.

Usage: python3 tools/build.py <page.html> <default-lang> <out-dict.json> <tr1.json> [tr2.json ...]
"""
import json, re, sys

RUNTIME = r"""
<script id="cumi-i18n" type="application/json">__DICT__</script>
<script>
(function(){
  "use strict";
  var dataEl = document.getElementById('cumi-i18n');
  var DICT = dataEl ? JSON.parse(dataEl.textContent) : {ko:{},id:{},en:{}};
  var DEF = document.documentElement.getAttribute('data-default-lang') || 'ko';
  var LANGS = ['ko','id','en'];
  var ATTRS = ['aria-label','alt','title','placeholder','content','data-label'];
  var nodes = [].slice.call(document.querySelectorAll('[data-i]'));
  var orig = {};
  nodes.forEach(function(el){
    var k = el.getAttribute('data-i');
    if(!(k in orig)) orig[k] = el.innerHTML;
  });
  var aNodes = {};
  ATTRS.forEach(function(a){ aNodes[a] = [].slice.call(document.querySelectorAll('[data-i-'+a+']')); });
  function pick(k, lang){
    if(lang === 'ko') return orig[k];
    var d = DICT[lang];
    return (d && d[k] != null) ? d[k] : null;
  }
  function setLang(lang, opts){
    if(LANGS.indexOf(lang) < 0) lang = DEF;
    nodes.forEach(function(el){
      var v = pick(el.getAttribute('data-i'), lang);
      if(v != null) el.innerHTML = v;
    });
    ATTRS.forEach(function(a){
      aNodes[a].forEach(function(el){
        var v = pick(el.getAttribute('data-i-'+a), lang);
        if(v != null) el.setAttribute(a, v);
      });
    });
    document.documentElement.lang = lang;
    var bs = document.querySelectorAll('.langsw button');
    for(var i=0;i<bs.length;i++){
      bs[i].setAttribute('aria-pressed', bs[i].getAttribute('data-lang') === lang ? 'true' : 'false');
    }
    try{ localStorage.setItem('cumi_lang', lang); }catch(e){}
    var links = document.querySelectorAll('a[href$=".html"], a[href*=".html?"]');
    for(var j=0;j<links.length;j++){
      var href = links[j].getAttribute('href') || '';
      if(href.indexOf('http') === 0) continue;
      var base = href.split('?')[0];
      links[j].setAttribute('href', base + '?lang=' + lang);
    }
    if(opts && opts.url){
      try{
        var u = new URL(location.href);
        if(lang === DEF) u.searchParams.delete('lang'); else u.searchParams.set('lang', lang);
        history.replaceState(null, '', u.pathname + u.search + u.hash);
      }catch(e){}
    }
  }
  window.cumiSetLang = setLang;
  var bs = document.querySelectorAll('.langsw button');
  for(var i=0;i<bs.length;i++){
    (function(b){ b.addEventListener('click', function(){ setLang(b.getAttribute('data-lang'), {url:true}); }); })(bs[i]);
  }
  var initial = null;
  try{ initial = new URLSearchParams(location.search).get('lang'); }catch(e){}
  if(!initial){ try{ initial = localStorage.getItem('cumi_lang'); }catch(e){} }
  if(!initial) initial = DEF;
  setLang(initial, {url:false});
})();
</script>
"""

def main():
    page, default_lang, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    trs = sys.argv[4:]
    merged = {"id": {}, "en": {}}
    for t in trs:
        d = json.load(open(t, encoding="utf-8"))
        for lang in ("id", "en"):
            merged[lang].update(d.get(lang, {}))
    src = open(page, encoding="utf-8").read()
    # coverage check
    keys = set(re.findall(r'data-i="(\d+)"', src)) | set(re.findall(r'data-i-[a-z-]+="(a\d+|L\d+)"', src))
    for lang in ("id", "en"):
        missing = sorted(keys - set(merged[lang].keys()), key=lambda x: (x[0] != 'a', int(x.lstrip('a')) if x.lstrip('a').isdigit() else 0))
        extra = set(merged[lang].keys()) - keys
        print(f"  {lang}: {len(keys)} keys, missing {len(missing)} {missing[:12]}, extra {len(extra)}")
    payload = json.dumps(merged, ensure_ascii=False, separators=(",", ":"))
    block = RUNTIME.replace("__DICT__", payload)
    src = re.sub(r'\n?<script id="cumi-i18n"[\s\S]*?</script>\n<script>\n\(function\(\)\{\n  "use strict";[\s\S]*?\n</script>\n', "\n", src)
    src = src.replace("</body>", block + "\n</body>")
    if 'data-default-lang' not in src:
        src = src.replace("<html ", '<html data-default-lang="%s" ' % default_lang, 1)
    open(page, "w", encoding="utf-8").write(src)
    json.dump(merged, open(outp, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{page}: injected {len(payload)} bytes of i18n, default {default_lang}")

if __name__ == "__main__":
    main()
