import sys,re
from bs4 import BeautifulSoup
def grid(t):
    out=[];carry={}
    for r in t.find_all('tr'):
        row=[];c=0;cells=r.find_all(['td','th']);i=0
        while i<len(cells) or c in carry:
            if c in carry:
                n,x=carry[c]; row.append(x); 
                if n>1: carry[c]=(n-1,x)
                else: del carry[c]
                c+=1; continue
            x=cells[i]; i+=1
            txt=re.sub(r'\[[^\]]*\]','',x.get_text(' ')).replace('\xa0',' ').strip(); txt=re.sub(r'\s+',' ',txt)
            cs=int(re.sub(r'\D','',x.get('colspan','1')) or 1); rs=int(re.sub(r'\D','',x.get('rowspan','1')) or 1)
            for k in range(cs):
                row.append(txt)
                if rs>1: carry[c]=(rs-1,txt)
                c+=1
        out.append(row)
    return out
if __name__=='__main__':
    for f in sys.argv[1:]:
        s=BeautifulSoup(open(f).read(),'lxml'); print('##',f)
        for n,t in enumerate(s.find_all('table',class_='wikitable')):
            g=grid(t)
            h=t.find_previous(['h2','h3','h4']); print(n,h and h.get_text()[:40],len(g),[x[:14] for x in (g[0] if g else [])][:16]); 
            if len(g)>3 and len(g)>20: print('   ',[x[:12] for x in g[3]])
