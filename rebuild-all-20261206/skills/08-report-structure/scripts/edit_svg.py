"""Patch named source SVG elements and prove all other XML subtrees unchanged."""
import argparse,hashlib,json,copy
from pathlib import Path
import xml.etree.ElementTree as ET
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def edit(source,patch,out):
    tree=ET.parse(source);root=tree.getroot();original=copy.deepcopy(root);changed=[]
    for op in patch:
        hits=[e for e in root.iter() if e.get('id')==op['id']]
        if len(hits)!=1:raise ValueError('SVG id absent or ambiguous: '+op['id'])
        e=hits[0]
        if 'expected_text' in op and ''.join(e.itertext())!=op['expected_text']:raise ValueError('Source version mismatch')
        if 'text' in op:
            if len(e):raise ValueError('Target the exact text/tspan id, not its parent group')
            e.text=op['text']
        for k,v in op.get('attributes',{}).items():
            if k=='id':raise ValueError('Stable ids must be retained')
            e.set(k,str(v))
        changed.append(op['id'])
    # Replacing changed subtrees in a copy permits an exact XML comparison.
    check=copy.deepcopy(root)
    for node in list(check.iter()):
        if node.get('id') in changed:
            old=next(x for x in original.iter() if x.get('id')==node.get('id'))
            node.attrib.clear();node.attrib.update(old.attrib);node.text=old.text;node.tail=old.tail
            for child in list(node):node.remove(child)
            for child in old:node.append(copy.deepcopy(child))
    if ET.tostring(check)!=ET.tostring(original):raise ValueError('Unscoped XML changes detected')
    tree.write(out,encoding='utf-8',xml_declaration=True)
    report={'source_sha256':sha(source),'output_sha256':sha(out),'changed_ids':changed,'unrelated_subtrees_unchanged':True,'layout_review':'Required when text or geometry changes'}
    Path(out).with_suffix('.diff.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--patch',required=True);p.add_argument('--out',required=True);a=p.parse_args();edit(a.source,json.loads(Path(a.patch).read_text(encoding='utf-8-sig')),a.out)
