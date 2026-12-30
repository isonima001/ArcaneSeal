"""Offline package and record checks. Run after build.py, no game launch required."""
from pathlib import Path
from struct import unpack_from,pack
from zipfile import ZipFile
import io
import re
import build

def fields(body):
    i=0
    out={}
    while i<len(body):
        tag,n=unpack_from('<4sH',body,i)
        i+=6
        assert i+n<=len(body)
        out.setdefault(tag.decode(),[]).append(body[i:i+n])
        i+=n
    return out

def read_esp(raw):
    assert raw[:4]==b'TES4' and unpack_from('<I',raw,8)[0]&0x200
    idx=24+unpack_from('<I',raw,4)[0]
    header=fields(raw[24:idx])
    assert header['MAST']==[b'Skyrim.esm\0']
    total=0
    res={}
    while idx<len(raw):
        sig,sz,kind,level=unpack_from('<4sI4sI',raw,idx)
        assert sig==b'GRUP' and level==0 and 24<sz<=len(raw)-idx
        total+=1
        nxt=idx+sz
        idx+=24
        while idx<nxt:
            tag,n,flags,fid,rev,version=unpack_from('<4sIIIIH',raw,idx)
            assert tag==kind and not flags and version==44 and fid not in res
            assert 0x1000800<=fid<0x1001000
            idx+=24
            res[fid]=(kind,fields(raw[idx:idx+n]))
            idx+=n
            total+=1
        assert idx==nxt
    _,count,nextid=unpack_from('<fII',header['HEDR'][0])
    assert count==total and nextid==(max(res)&0xFFF)+1
    return res

def pex_strings(data):
    fh=io.BytesIO(data)
    def short():return int.from_bytes(fh.read(2),'big')
    def string():
        n=short()
        b=fh.read(n)
        assert len(b)==n
        return b.decode('utf8')
    assert fh.read(8)==bytes.fromhex('fa57c0de03020001')
    fh.read(8)
    assert string().endswith('.psc') and string()=='ArcaneSeal' and string()=='Build'
    values=[string() for _ in range(short())]
    assert all('ASL_TRANSLATE_' not in x for x in values)
    return values

def main():
    out=build.BASE/'dist'
    with ZipFile(out/build.ARCHIVE) as z:
        assert z.testzip() is None and len(z.namelist())==10+len(build.DOCS)
        for doc in build.DOCS:
            assert z.read('Docs/ArcaneSeal/'+doc)==(build.BASE/doc).read_bytes()
        assert z.read("SKSE/Plugins/ArcaneSealUI.dll")==(build.WORK/'native/ArcaneSealUI.dll').read_bytes()
        r=read_esp(z.read('ArcaneSeal.esp'))
        assert len(r)==13
        assert z.read('SEQ/ArcaneSeal.seq')==pack('<I',0x1000800)
        typ,q=r[0x1000800]
        assert typ==b'QUST' and q['ALFR']==[pack('<I',20)] and q['DNAM'][0][0]&1
        v=q['VMAD'][0]
        assert unpack_from('<HHHBHHH',v)==(5,2,0,2,0,0,1)
        assert unpack_from('<HHIHHH',v,13)==(0,0,0x1000800,5,2,1)
        assert v[27:]==b'\x0a\x00ASL_Player\x00\x00\x00'
        assert r[0x1000801][0]==b'CONT' and r[0x1000801][1]['DATA'][0]==bytes(5)
        assert r[0x1000802][1]['EFID'][0]==pack('<I',0x10ced9)
        assert r[0x1000813][1]['ITXT'][4].decode().rstrip('\0')=='查看判级'
        for i in range(0x810,0x81a):
            typ,data=r[0x1000000+i]
            assert typ==b'MESG' and data['DNAM'][0]==pack('<I',1)
            for x in data['ITXT']+data['DESC']:
                assert x.decode().endswith('\0')
        player=z.read('Source/Scripts/ASL_Player.psc').decode()
        assert player.replace('\r\n','\n')==(build.BASE/'ASL_Player.psc').read_text(encoding='utf8')
        strings=pex_strings(z.read('Scripts/ASL_Player.pex'))
        for val in re.findall(r'"([^"\n]*)"',player):
            if not val.isascii():assert val in strings,val
        for fn in ['OnPlayerLoadGame','OnObjectEquipped','OnObjectUnequipped','OnKeyDown','RequiredLevel','Unseal','Bind','Validate','Publish','Mark','Restore','Sync','Next','WaitMenuMode']:
            assert fn.lower() in [k.lower() for k in strings], fn
        for bad in ['ResetAllVariants','SetArmorRating','GetWeightClass','SetWeightClass','SetWeight','SetEnchantment','ModActorValue','RemoveAllItems','Delete']:
            assert bad.lower() not in [k.lower() for k in strings]
        bridge=z.read("Source/Scripts/ASL_Native.psc").decode()
        exported=pex_strings(z.read("Scripts/ASL_Native.pex"))
        cpp=(build.BASE/'native/main.cpp').read_text(encoding='utf-8')
        fns=re.findall(r'Function (\w+)\(',bridge)
        assert len(fns)==12 and all(f in exported and 'ASL_BIND('+f+')' in cpp for f in fns)
        assert sorted(set(re.findall(r'ASL_Native\.(\w+)\(',player)))==sorted(fns)
        native=z.read("SKSE/Plugins/ArcaneSealUI.dll")
        assert native[:2]==b'MZ' and b'SKSEPlugin_Query' in native and b'SKSEPlugin_Load' in native
        assert b'ArcaneSeal/index.html' in native and b'Arcane Seal 0.2.1 / SE 1.5.97' in native
        for ui in ['index.html','seal.js','seal.css']:
            assert z.read('PrismaUI/views/ArcaneSeal/'+ui)==(build.BASE/'ui'/ui).read_bytes()
        assert z.read('ArcaneSeal.esp') == build.make_esp()
        print('Notices, ESP, quest layout, vault, spell, both PEX, SKSE DLL and UI files verified.')
if __name__=='__main__':main()
