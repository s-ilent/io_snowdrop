"""Lossless, line-oriented reader for the observed Juice metadata dialect.
No schema loading, evaluation, or runtime object construction.
"""
import base64
import hashlib
import math
import re


class JuiceError(ValueError):
    pass


IDENT = r'[A-Za-z_][A-Za-z0-9_]*'
HEADER = re.compile(r'('+IDENT+r')(?:[ \t]+([^<>\s]+))?(?:[ \t]+<([^<>]*)>)?')
FIELD = re.compile(r'('+IDENT+r')[ \t]+(.+)')
INT = re.compile(r'[+-]?[0-9]+')
NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')
UID = re.compile(r'[0-9a-fA-F]{32}')


def scalar(text):
    """Interpret only observed lexical forms; raw spelling is retained by caller."""
    if text in ('TRUE', 'FALSE'):
        return 'bool', text == 'TRUE'
    if UID.fullmatch(text):
        return 'uid_candidate', text
    if INT.fullmatch(text) and len(text) <= 20:
        return 'int', int(text)
    if NUMBER.fullmatch(text) and len(text) <= 64 and not INT.fullmatch(text):
        value = float(text)
        if math.isfinite(value):
            return 'float', value
    if ';' in text:
        parts = text.split(';')
        if len(parts) <= 256 and all(len(p)<=64 and NUMBER.fullmatch(p) for p in parts):
            values = [float(p) for p in parts]
            if all(map(math.isfinite, values)):
                return 'numeric_sequence', values
    if text.startswith('"') and text.endswith('"') and '"' not in text[1:-1] and '\\' not in text:
        return 'quoted_string', text[1:-1]
    return 'text', text


def parse(raw, *, max_bytes=16*1024*1024, max_depth=64, max_lines=200000):
    if len(raw)>max_bytes:
        raise JuiceError('Juice byte budget exceeded')
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise JuiceError('invalid Juice UTF-8') from exc
    if '\0' in text or text.startswith('\ufeff'):
        raise JuiceError('unsupported Juice text encoding')
    lines = []
    at = 0
    for i, line in enumerate(raw.splitlines(keepends=True), 1):
        if i > max_lines:
            raise JuiceError('Juice line budget exceeded')
        value = line.decode('utf-8').strip()
        if value:
            lines.append((i, at, len(line), value))
        at += len(line)
    out = []; stack = [out]; blocks=[]; i=0
    def fail(line, msg):
        raise JuiceError(f'line {line}: {msg}')
    while i < len(lines):
        line, offset, size, value = lines[i]
        location = {'line':line,'offset':offset,'size':size}
        if value == '}':
            if len(stack)==1: fail(line,'unmatched closing brace')
            blocks.pop()['close'] = location
            stack.pop(); i+=1; continue
        if value == '{': fail(line,'unexpected opening brace')
        if value.startswith('include '):
            if len(stack)!=1: fail(line,'nested include unsupported')
            operand=value[len('include '):].strip()
            kind, path=scalar(operand)
            if not operand or kind not in ('text','quoted_string') or '"' in path or any(x in path for x in '{}<>'):
                fail(line,'unsupported include operand')
            stack[-1].append(dict(location,kind='include',raw_value=operand,path=path))
            i+=1;continue
        if i+1 < len(lines) and lines[i+1][3]=='{':
            m=HEADER.fullmatch(value)
            if m is None: fail(line,'unsupported block header')
            if len(blocks)>=max_depth: fail(line,'Juice depth budget exceeded')
            name, label, attributes=m.groups()
            open_line, open_at, open_size, _=lines[i+1]
            row=dict(location,kind='block',name=name,label=label,attributes_raw=attributes,
                     header=value,open={'line':open_line,'offset':open_at,'size':open_size},children=[])
            stack[-1].append(row);blocks.append(row);stack.append(row['children']);i+=2;continue
        m=FIELD.fullmatch(value)
        if len(stack)==1 or m is None or any(c in value for c in '{}<>'):
            fail(line,'unsupported statement')
        name, operand=m.groups();kind, typed=scalar(operand)
        stack[-1].append(dict(location,kind='field',name=name,raw_value=operand,value_kind=kind,value=typed));i+=1
    if blocks: fail(blocks[-1]['line'],'unclosed block')
    if not any(r['kind']=='block' for r in out):
        raise JuiceError('no root block')
    return out


def walk(rows):
    for row in rows:
        yield row
        if row['kind']=='block':
            yield from walk(row['children'])


def references(rows):
    """Retain include and path-valued field candidates, without loading them."""
    from .dependencies import resource_path
    result=[]
    for row in walk(rows):
        if row['kind']=='include':
            path=row['path']; kind='include'
        elif row['kind']=='field' and row['value_kind'] in ('text','quoted_string'):
            path=row['value']; kind='field_candidate'
        else: continue
        if resource_path(path):
            result.append({'path':path,'kind':kind,'line':row['line'],'offset':row['offset'],
                           'field':row.get('name')})
    return result


def capture(raw):
    raw=bytes(raw)
    result={'schema':'snowdrop.juice.source/1','size':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),
            'raw_base64':base64.b64encode(raw).decode('ascii'),'status':'raw_only'}
    try:
        rows=parse(raw)
    except JuiceError as exc:
        result['diagnostic']=str(exc);return result
    result.update(status='decoded',statements=rows,references=references(rows))
    return result
