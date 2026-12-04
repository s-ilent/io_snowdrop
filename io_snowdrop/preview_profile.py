"""Declarative preview rules, separate from native resource interpretation."""
import json
from pathlib import Path
from .mmb24 import require


def load_profile(path=None):
    path = Path(path) if path else Path(__file__).with_name('profiles')/'legacy_rayman.json'
    profile = json.loads(path.read_text(encoding='utf-8'))
    require(isinstance(profile,dict) and profile.get('schema')==1,'unsupported preview profile')
    require(isinstance(profile.get('rules'),list),'invalid preview profile rules')
    for rule in profile['rules']:
        require(isinstance(rule,dict) and isinstance(rule.get('model_contains'),str) and bool(rule['model_contains']),'invalid preview model selector')
        require(isinstance(rule.get('materials',{}),dict) and all(isinstance(k,str) and isinstance(v,dict) for k,v in rule.get('materials',{}).items()),'invalid preview materials')
        for alt in rule.get('alternates',[]):
            require(isinstance(alt.get('when_present'),str) and isinstance(alt.get('label'),str) and isinstance(alt.get('meshes'),list) and all(isinstance(n,str) for n in alt['meshes']),'invalid preview alternate rule')
    for rule in profile.get('bone_categories',[]):
        require(isinstance(rule.get('category'),str) and all(isinstance(rule.get(k,[]),list) and all(isinstance(x,str) for x in rule.get(k,[])) for k in ('exact','prefix','suffix','contains','parent')),'invalid category rule')
    require(isinstance(profile.get('hidden_categories',[]),list) and all(isinstance(x,str) for x in profile.get('hidden_categories',[])),'invalid hidden categories')
    return profile


def matching(profile,model):
    return [r for r in profile.get('rules',[]) if r['model_contains'] in model]


def preview_material(profile,model,mesh):
    matches=[r['materials'][mesh] for r in matching(profile,model) if mesh in r.get('materials',{})]
    require(len(matches)<=1,'ambiguous preview material rules')
    return dict(matches[0]) if matches else {}


def alternate_labels(sections,profile):
    result={}
    for rule in profile.get('rules',[]):
        for alt in rule.get('alternates',[]):
            selected=[s for s in sections if alt.get('model_contains',rule['model_contains']).casefold() in s.path.stem.casefold()]
            names={s.mesh.name for s in selected}
            if alt['when_present'] not in names:continue
            for s in selected:
                if s.mesh.name in alt['meshes']:
                    require(id(s) not in result,'ambiguous preview alternate rule')
                    result[id(s)]=alt['label']
    return result


def categories(bones,profile):
    result=[]
    for bone in bones:
        n=bone.name.lower();parent=result[bone.parent] if bone.parent>=0 else ''
        category='Body'
        for rule in profile.get('bone_categories',[]):
            if (n in rule.get('exact',[]) or n.startswith(tuple(rule.get('prefix',[]))) or n.endswith(tuple(rule.get('suffix',[]))) or any(x in n for x in rule.get('contains',[])) or parent in rule.get('parent',[])):
                category=rule['category'];break
        result.append(category)
    return result
