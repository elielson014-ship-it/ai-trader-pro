"""Leituras educativas da Lógica do Preço (somente candles fechados).
Regras de classificação inspiradas nas páginas 6-46 do material de estudo.
Não são gatilhos automáticos nem previsão de direção.
"""
import math

def price_logic(frame, count=60):
    if frame is None or len(frame)<2:
        return {"patterns": [], "levels": []}
    bars=frame.tail(count).reset_index(drop=True)
    patterns=[]
    levels=[]
    for i,row in bars.iterrows():
        o,h,l,c=(float(row[k]) for k in ("open","high","low","close"))
        if not all(map(math.isfinite,(o,h,l,c))) or h<max(o,c) or l>min(o,c):
            continue
        span=h-l
        if span<=0 or abs(c-o)<span*.08:
            continue
        direction="ALTA" if c>o else "BAIXA"
        tol=max(span*.025,abs(c)*1e-9)
        opening_wick=(o-l) if c>o else (h-o)
        closing_wick=(h-c) if c>o else (c-l)
        opening_bare=opening_wick<=tol
        closing_bare=closing_wick<=tol
        if opening_bare and closing_bare:
            kind="Comando nível 1 (sem pavios)"
        elif opening_bare:
            kind="Comando nível 2 (sem pavio de abertura)"
        elif closing_bare:
            kind="Fechamento de preço / nível 3"
        elif abs(c-o)/span>=.65:
            kind="Vela de força (corpo predominante)"
        else:
            continue
        patterns.append({"index":i,"direction":direction,"type":kind})
        if kind.startswith("Comando") or kind.startswith("Fechamento"):
            mid=(o+c)/2
            values=[("50% do corpo",mid)]
            if "nível 1" in kind:
                values += [("Abertura",o),("Fechamento",c)]
            elif "nível 2" in kind:
                values += [("Abertura",o)]
            else:
                values += [("Fechamento",c)]
            for name,value in values:
                levels.append({"index":i,"direction":direction,"name":name,"price":value})
    # Taxa dividida: duas velas consecutivas de mesma direção,
    # com a segunda iniciando novo trecho sem pavio na abertura.
    for i in range(1,len(bars)):
        a,b=bars.iloc[i-1],bars.iloc[i]
        if (a.close>a.open)!=(b.close>b.open) or a.close==a.open or b.close==b.open:
            continue
        span=float(b.high-b.low)
        if span<=0:continue
        wick=float(b.open-b.low if b.close>b.open else b.high-b.open)
        if wick<=max(span*.025,abs(float(b.close))*1e-9):
            patterns.append({"index":i,"direction":"ALTA" if b.close>b.open else "BAIXA",
                             "type":"Possível taxa dividida (continuidade)"})
            levels.append({"index":i,"direction":"ALTA" if b.close>b.open else "BAIXA",
                           "name":"Junção / taxa dividida","price":float(b.open)})
    return {"patterns":patterns[-15:],"levels":levels[-25:]}
