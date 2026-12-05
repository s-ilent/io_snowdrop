"""Small source-backed costume catalogue for browsing, not a Fruit interpreter."""
import json
import re
from pathlib import PurePosixPath


def parse(raw):
    if len(raw)>256*1024:
        raise ValueError('costume definition too large')
    lines=[s.strip() for s in raw.decode('utf-8').splitlines() if s.strip()]
    first=0
    while first<len(lines) and lines[first].startswith('include '):first+=1
    lines=lines[first:]
    if first==0 or len(lines)<2 or not lines[0].startswith('Costume ') or lines[1]!='{':
        raise ValueError('unsupported costume header')
    row={'name_guid':None,'source_name':None,'main_gears':[],'shop_gears':[], 'portrait':None,'thumbnail':None}
    stack=[]; pending=None
    for i,line in enumerate(lines):
        if line=='{':
            if pending is None:raise ValueError('unexpected costume opening brace')
            stack.append(pending);pending=None
        elif line=='}':
            if not stack or pending is not None:raise ValueError('unexpected costume closing brace')
            stack.pop()
        elif i+1<len(lines) and lines[i+1]=='{':
            if pending is not None:raise ValueError('invalid costume block')
            pending=line.split()[0]
        elif len(stack)==1 and line.startswith('myName '):
            if row['name_guid'] is not None:raise ValueError('duplicate costume name')
            name=json.loads(line[len('myName '):])
            guid=re.search(r'\bguid = #([0-9A-Fa-f]{32})(?:,|$)',name)
            label=re.search(r'\btext = "([^"\r\n]*)"',name)
            if not guid:raise ValueError('missing costume name GUID')
            row['name_guid']=guid[1].casefold();row['source_name']=label[1] if label else None
        elif len(stack)==1 and line.startswith(('myCostumeIcon ','myThumbnail ')):
            key,value=line.split(' ',1);value=value.strip()
            row['portrait' if key=='myCostumeIcon' else 'thumbnail']=value
        elif line.startswith('myFilePath '):
            if len(stack)!=6 or stack[2:]!=['myGearCategories','GPF_EPC_GearCategory','myGears','GPF_EPC_Gear']:
                raise ValueError('unexpected costume gear nesting')
            kind={'myGearsCollection':'main_gears','myCostumeImpostorGearsCollection':'shop_gears'}.get(stack[1])
            if kind is None:raise ValueError('unknown costume gear collection')
            path=json.loads(line[len('myFilePath '):])
            if not isinstance(path,str) or PurePosixPath(path).suffix.lower()!='.mgraphobject':raise ValueError('invalid costume gear path')
            row[kind].append(path)
        elif not stack:
            raise ValueError('unexpected costume statement outside root')
    if stack or pending or not row['name_guid'] or not row['main_gears']:
        raise ValueError('incomplete costume definition')
    return row


def label(row, translations):
    text=translations.get(row['name_guid'])
    return text or row['source_name']
