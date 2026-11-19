# Usage: python3 md2html.py docs/04-architecture.md docs/04-architecture.html "Stat1:val,Stat2:val"
# Converts the architecture markdown to HTML using the intake-analyzer template CSS.
import re,html,sys
src,dst,stats=sys.argv[1],sys.argv[2],sys.argv[3]
T=open('.claude/skills/intake-analyzer/references/html-template.html').read().splitlines()
head='\n'.join(T[:109]).replace('{{','').replace('}}','')
md=open(src).read()
head=re.sub(r'<title>.*?</title>',lambda _: '<title>'+html.escape(re.search(r'^# (.+)$',md,re.M).group(1))+'</title>',head)
def inl(s):
    s=html.escape(s,quote=False)
    s=re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',s); s=re.sub(r'`([^`]+)`',r'<code>\1</code>',s)
    return re.sub(r'\b((?:AD|ADR|RSK|CR|BR|FR|GAP|Q|ST|INT|MOD)-[\w.]+)',r'<span class="id">\1</span>',s)
out=[];L=md.split('\n');i=0;secs=[]
while i<len(L):
    l=L[i]
    if l.startswith('```'):
        lang=l[3:].strip();j=i+1;buf=[]
        while not L[j].startswith('```'): buf.append(L[j]);j+=1
        t=html.escape('\n'.join(buf))
        out.append(f'<pre class="mermaid">{t}</pre>' if lang=='mermaid' else f'<pre style="background:#f4f4f5;padding:12px;border-radius:8px;overflow:auto">{t}</pre>')
        i=j+1;continue
    if l.startswith('|'):
        rows=[]
        while i<len(L) and L[i].startswith('|'):
            if not re.match(r'^\|[\s\-|]+\|$',L[i]): rows.append([c.strip() for c in L[i].strip('|').split('|')])
            i+=1
        h=''.join(f'<th>{inl(c)}</th>' for c in rows[0])
        b=''.join('<tr>'+''.join(f'<td>{inl(c)}</td>' for c in r)+'</tr>' for r in rows[1:])
        out.append(f'<div style="overflow-x:auto"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>');continue
    if l.startswith('## '):
        if secs: out.append('</section>')
        secs.append(re.sub(r'^\d+\.\s*','',l[3:])); out.append(f'<section id="s{len(secs)}"><h2>{inl(l[3:])}</h2>')
    elif l.startswith('### '): out.append(f'<h3 style="margin:22px 0 10px">{inl(l[4:])}</h3>')
    elif l.startswith('- '):
        items=[]
        while i<len(L) and L[i].startswith('- '): items.append(f'<li>{inl(L[i][2:])}</li>');i+=1
        out.append('<div class="card"><ul>'+''.join(items)+'</ul></div>');continue
    elif l.strip() and not l.startswith(('# ','> ')): out.append(f'<p>{inl(l)}</p>')
    i+=1
out.append('</section>')
title=re.search(r'^# (.+)$',md,re.M).group(1)
one=re.search(r'^> \*\*Recommendation in one line:\*\* (.+)$',md,re.M).group(1)
nav=''.join(f'<a href="#s{n+1}">{html.escape(t[:22])}</a>' for n,t in enumerate(secs))
st=''.join(f'<div class="stat"><b>{v}</b><span>{k}</span></div>' for k,v in (p.split(':',1) for p in stats.split(',')))
hero=f'<header class="hero"><div class="wrap"><h1>{inl(title)}</h1><div class="tag">{inl(one)}</div><div class="stats">{st}</div></div></header><nav><div class="wrap">{nav}</div></nav><main class="wrap">'
open(dst,'w').write(head+'\n</head><body>'+hero+'\n'.join(out)+'</main><script>mermaid.initialize({startOnLoad:true,theme:"neutral",flowchart:{curve:"basis"}});</script></body></html>')
