"""Explainable classroom scoring; heuristics are not validated model outputs."""
import re

ASPECTS = {
 'Product quality': ['coffee','espresso','latte','drink','taste','pastry','muffin','food','tea','brownie'],
 'Service': ['service','staff','barista','wait','queue','order','employee'],
 'Atmosphere': ['atmosphere','ambience','music','noise','quiet','noisy','seat','table','space'],
 'Value': ['price','value','expensive','cheap','affordable','cost','overpriced'],
}
POSITIVE={'great','excellent','delicious','friendly','fast','quiet','comfortable','affordable','good','fresh','helpful','smooth','perfect'}
NEGATIVE={'bad','poor','stale','slow','rude','noisy','expensive','overpriced','cold','burnt','dirty','bitter'}

def demo_score(text):
    sentences=[s.strip() for s in re.split(r'[.!?;\n]+',text) if s.strip()]
    result=[]
    for aspect, keywords in ASPECTS.items():
        relevant=[s for s in sentences if set(re.findall(r'\b[a-z]+\b',s.lower())) & set(keywords)]
        evidence=' '.join(relevant)
        tokens=set(re.findall(r'\b[a-z]+\b', evidence.lower()))
        pos=sorted(tokens & POSITIVE); neg=sorted(tokens & NEGATIVE)
        score=None
        if evidence and (pos or neg):
            score=3 if pos and neg else (4 if pos else 2)
        result.append({'Aspect':aspect,'Score':score,'Evidence':evidence or 'Not mentioned',
            'Explanation': ('Mixed cues' if pos and neg else 'Positive cues' if pos else 'Negative cues' if neg else 'Insufficient evaluative evidence') +
            (': '+', '.join(pos+neg) if pos or neg else '')})
    return result

def parse_ai_score(text, review):
    import json
    raw=text.strip()
    if raw.startswith('```'):
        raw=raw.split('\n',1)[1].rsplit('```',1)[0].strip()
    obj=json.loads(raw)
    if not isinstance(obj,dict) or set(obj) != set(ASPECTS):
        raise ValueError('The analysis did not contain the four required aspects.')
    result=[]
    for aspect,row in obj.items():
        
        if not isinstance(row,dict):
            raise ValueError('Invalid aspect object.')
        score=row.get('score'); evidence=row.get('evidence'); reason=row.get('reason')
        if score is not None and (type(score) is not int or not 1 <= score <= 5):
            raise ValueError('Invalid numerical score.')
        if not isinstance(evidence,str) or not isinstance(reason,str):
            raise ValueError('Missing evidence or explanation.')
        if score is not None and (not evidence.strip() or evidence.casefold() not in review.casefold()):
            raise ValueError('A scored aspect must quote evidence from the review.')
        result.append({'Aspect':aspect,'Score':score,'Evidence':evidence,'Explanation':reason})
    return result
