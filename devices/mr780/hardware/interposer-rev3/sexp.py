import re
TOK=re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()]+')
def parse(t):
    st=[[]]
    for m in TOK.finditer(t):
        x=m.group(0)
        if x=='(': st.append([])
        elif x==')': l=st.pop(); st[-1].append(l)
        else: st[-1].append(x)
    return st[0][0]
def dump(e,ind=0):
    if not isinstance(e,list): return e
    if all(not isinstance(c,list) for c in e) or len(str(e))<80:
        return '('+' '.join(dump(c) for c in e)+')'
    s='('+' '.join(dump(c) for c in e if not isinstance(c,list))
    for c in e:
        if isinstance(c,list): s+='\n'+'  '*(ind+1)+dump(c,ind+1)
    return s+')'
K='/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/'
_cache={}
def lib(name):
    if name not in _cache: _cache[name]=parse(open(K+name+'.kicad_sym').read())
    return _cache[name]
def symbol(libname,sym):
    L=lib(libname)
    for e in L:
        if isinstance(e,list) and e[0]=='symbol' and e[1]=='"%s"'%sym: return e
    raise KeyError(sym)
def pins(s,libname=None):
    out=[]
    def walk(e):
        if isinstance(e,list):
            if e and e[0]=='pin':
                at=[c for c in e if isinstance(c,list) and c[0]=='at'][0]
                nm=[c for c in e if isinstance(c,list) and c[0]=='name'][0][1].strip('"')
                nu=[c for c in e if isinstance(c,list) and c[0]=='number'][0][1].strip('"')
                ln=[c for c in e if isinstance(c,list) and c[0]=='length'][0][1]
                out.append(dict(num=nu,name=nm,type=e[1],x=float(at[1]),y=float(at[2]),a=float(at[3]),len=float(ln)))
            else:
                for c in e: walk(c)
    walk(s); return out
