import re
from decimal import Decimal
ITEMS={'HX-4073':'Breville 54mm Rosewood Curved','HX-4073-W':'Breville 54mm White Curved','HX-4021':'E61 58mm Rosewood Curved','HX-4009':'Gaggia 58mm Rosewood Curved','HX-4188C':'Rosewood WDT 8 needles','HX-4003':'Ripple Tamper','HX-4005V':'V-shape Distributor','Small WDT':'Small WDT Tool','HX-2044':'Black Magnetic Funnel','HX-4016':'Stainless Puck Screen 1.2mm','HX-2064':'Black Rectangular Knock Box'}
def parse_owen(text):
    text=text.split('Bank Information:')[0]; lines=text.splitlines(); result=[]; shipping=Decimal(0); invoice=re.search(r'Invoice No\.\s*(\d+)',text); total=re.search(r'\bTotal\s+US\$([\d,.]+)',text)
    for i,line in enumerate(lines):
        m=re.search(r'^\s*(HX-[\w-]+|Small WDT)\b.*?\s(\d+)\s+US\$([\d,.]+)\s+US\$([\d,.]+)',line)
        if not m:continue
        code,q,c,amount=m.groups();q=int(q);c=Decimal(c.replace(',',''));assert q*c==Decimal(amount.replace(',',''))
        variants=[]
        for following in lines[i+1:]:
            if re.match(r'\s*(HX-|Small WDT|DDP)',following):break
            v=re.search(r'(\d+)mm\s*(?:Series)?\s*:\s*(\d+)pcs',following)
            if v:variants.append((v[1],int(v[2])))
        if variants and sum(n for _,n in variants)!=q:raise ValueError('Variant quantity mismatch: '+code)
        for size,n in variants or [('',q)]:result.append(dict(code=code+('-'+size+'mm' if size else ''),description=ITEMS.get(code,code)+(' '+size+'mm' if size else ''),quantity=n,unit_cost=float(c),resale=n))
    for i,line in enumerate(lines):
        if 'DDP ocean shipping' in line:
            m=re.search(r'1\s+US\$([\d,.]+)\s+US\$', ' '.join(lines[i:i+3]));shipping=Decimal(m[1].replace(',','')) if m else Decimal(0)
    if not invoice or not total or not result or sum(Decimal(str(r['unit_cost']))*r['quantity'] for r in result)+shipping!=Decimal(total[1].replace(',','')):raise ValueError('Invoice totals do not reconcile; review manually.')
    return result,invoice[1],float(shipping)
