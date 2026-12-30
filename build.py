"""Build the Arcane Seal SE 1.5.97 distribution. See README.md."""
from __future__ import annotations
import argparse
import hashlib
import re
from pathlib import Path
import shutil
import struct as s
import subprocess
import zipfile

BASE = Path(__file__).resolve().parent
WORK = BASE / '.build'
OUT = BASE / 'dist'
ESP = 'ArcaneSeal.esp'
ARCHIVE = 'ArcaneSeal-0.2.1-SE-1.5.97.zip'
SCRIPT = 'ASL_Player'
BRIDGE = 'ASL_Native'
DOCS = ['LICENSE.txt','COPYING.txt','THIRD_PARTY.txt','SOURCE.txt','README-zh.txt',
        'licenses/CommonLibSSE-NG.txt','licenses/spdlog.txt','licenses/rapidcsv.txt','licenses/nlohmann-json.txt']
MESSAGES = {
    0x810: ('秘法铭刻', '在铭刻界面选择提供属性的装备、外观和灵魂石，确认后完成封印。', ['记下当前外观', '离开']),
    0x812: ('解除封印', '取回封存的装备，移除这件装备的专属外观，并还原原来的名称。灵魂石不会返还。', ['解封', '离开']),
    0x813: ('管理封印', '现有 %.0f 件封印。前往附魔台按 Shift + F7 可选择背包物品。', ['取回装备', '切换负重补偿', '返回', '刷新外观', '查看判级', '离开']),
    0x814: ('取回装备', '确定解除刚才显示的封印并取回装备？若原装备已离开背包，名称将无法恢复。', ['取回', '下一件', '离开']),
    0x815: ('秘法铭刻', '当前装备需要附魔 %.0f 级，你的基础等级为 %.0f 级。按 Shift + F6 选择「查看判级」可查看原因。', ['返回']),
    0x816: ('秘法铭刻', '只接受一件独立的外观装备。暂时将多余的同款装备放到其他容器中，再回来封印。作为力量来源的装备可以有多件。', ['返回']),
    0x817: ('材料不足', '需要一颗预先装满的普通、大型或特大灵魂石。不使用黑色灵魂石或阿祖拉之星。', ['返回']),
}
for idx,gem in [(0x811,'普通'),(0x818,'大型'),(0x819,'特大')]:
    MESSAGES[idx]=('秘法铭刻', '将记下的外观绑定到当前装备，保留原装备属性和能力。封存的装备可以取回。'
         f'本次将消耗一颗已充满的{gem}灵魂石。附魔要求 %.0f 级，当前 %.0f 级。',
         ['确认封印','取消选择','离开'])
def p(fmt,*args):
    return s.pack('<'+fmt,*args)
def num(b,at=0):
    return s.unpack_from('<I',b,at)[0]
def z(t):
    return t.encode('utf-8') + b'\0'
def sub(tag,body):
    return p('4sH',tag.encode(),len(body))+body
def rec(tag,fid,body,flags=0):
    return p('4sIIIIHH',tag.encode(),len(body),flags,fid,0,44,0)+body
def identity(num):
    return 0x1000000 | num
def item(kind,local,name,*parts):
    return rec(kind,identity(local),sub('EDID',z('ASL_'+name))+b''.join(sub(a,b) for a,b in parts))
def make_esp():
    # One start-game-enabled quest. Its forced player alias receives equipment and load events.
    sn = SCRIPT.encode('ascii')
    alias = p('HHIHHHH',0,0,identity(0x800),5,2,1,len(sn))+sn+p('BH',0,0)
    vmad = p('HHHBHHH',5,2,0,2,0,0,1)+alias
    q = item('QUST',0x800,'Controller',('VMAD',vmad),('DNAM',p('HBBII',0x11,0,255,0,0)),
             ('NEXT',b''),('ANAM',p('I',1)),('ALST',p('I',0)),('ALID',z('Player')),
             ('FNAM',p('I',0)),('ALFR',p('I',0x14)),('VTCK',p('I',0)),('ALED',b''))
    # Only disabled, force-persistent references of this non-respawning container are instantiated.
    vault = item('CONT',0x801,'Vault',('OBND',bytes(12)),('FULL',z('铭刻匣')),('DATA',bytes(5)))
    # Magnitude is updated on this private ability only. Never edit a shared armor or actor base stat.
    bonus = item('SPEL',0x802,'Lighter',('OBND',bytes(12)),('FULL',z('秘法铭刻 · 轻盈')),
                 ('ETYP',p('I',0x13F44)),('DESC',z('魔法承担了甲胄与衣服之间的重量差。')),
                 ('SPIT',p('IIIfIIffI',0,0,4,0.0,0,0,0.,0.,0)),
                 ('EFID',p('I',0x10CED9)),('EFIT',p('fII',1,0,0)))
    msgs = [item('MESG',idx,'Menu'+str(idx),('DESC',z(desc)),('FULL',z(title)),
                 ('INAM',bytes(4)),('DNAM',p('I',1)),*(('ITXT',z(i)) for i in buttons))
            for idx,(title,desc,buttons) in MESSAGES.items()]
    groups = [('SPEL',[bonus]),('CONT',[vault]),('QUST',[q]),('MESG',msgs)]
    head = sub('HEDR',p('fII',1.7,sum(1+len(v) for _,v in groups),max(MESSAGES)+1))
    head += sub('CNAM',z('Arcane Seal'))+sub('SNAM',z('秘法铭刻 · 一次封印'))
    head += sub('MAST',z('Skyrim.esm'))+sub('DATA',bytes(8))
    data = rec('TES4',0,head,0x200)
    for label,items in groups:
        data += p('4sI4sIII',b'GRUP',24+sum(map(len,items)),label.encode(),0,0,0)+b''.join(items)
    return data

def prepare(game,skse,po3):
    inc=WORK/'headers'
    inc.mkdir(parents=True,exist_ok=True)
    # Only compile-time declarations from the user's own installation, never ship these.
    with zipfile.ZipFile(game/'Data'/'Scripts.zip') as zf:
        for f in zf.namelist():
            if f.lower().startswith('source/scripts/') and f.lower().endswith(('.psc','.flg')) and f.count('/')==2:
                name=Path(f).name
                body=zf.read(f)
                if name.lower().endswith('.flg') or (b';BEGIN FRAGMENT' not in body[:80] and
                    (b'extends form' in body[:160].lower() or b'hidden' in body[:160].lower() or b'native' in body.lower())):
                    (inc/name).write_bytes(body)
    for f in skse.glob('*.psc'):
        shutil.copyfile(f,inc/f.name)
    for file in po3.glob('*.psc'):
        shutil.copyfile(file,inc/file.name)
    return inc

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--game',type=Path,required=True,help='Skyrim SE root with Creation Kit tools')
    parser.add_argument('--skse',type=Path,help='Directory containing SKSE.psc')
    parser.add_argument('--po3',type=Path,required=True,help='Directory containing PO3_SKSEFunctions.psc')
    args=parser.parse_args()
    game=args.game.resolve()
    skse=(args.skse or game/'Data/scripts/Source').resolve()
    po3=args.po3.resolve()
    compiler=game/'Papyrus Compiler/PapyrusCompiler.exe'
    for path in [compiler, compiler.with_name('PapyrusAssembler.exe'),game/'Data/Scripts.zip',
                 skse/'SKSE.psc',po3/'PO3_SKSEFunctions.psc', WORK/'native/ArcaneSealUI.dll']:
        if not path.is_file():
            parser.error(f'Missing {path}. Check README.md and build the native plugin first.')
    stage=WORK/'mod021'
    src=stage/'Source'/'Scripts'
    dest=stage/'Scripts'
    for d in [src,dest,OUT]:d.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(BASE/(BRIDGE+'.psc'),src/(BRIDGE+'.psc'))
    (stage/ESP).write_bytes(make_esp())
    (stage/'SEQ').mkdir(exist_ok=True)
    (stage/'SEQ'/'ArcaneSeal.seq').write_bytes(p('I',identity(0x800)))
    # Bethesda's compiler consumes ANSI on this host. Resolve non-ASCII
    # literals in the UTF-8 PEX string table after assembling the script.
    literals={}
    def replace(match):
        value=match.group(1)
        if value.isascii():return match[0]
        key=f'ASL_TRANSLATE_{len(literals):03d}'
        literals[key]=value
        return '"'+key+'"'
    original=(BASE/(SCRIPT+'.psc')).read_text(encoding='utf-8')
    clean=re.sub(r'"([^"\n]*)"',replace,original)
    (src/(SCRIPT+'.psc')).write_text(clean,encoding='ascii')
    inc=prepare(game,skse,po3)
    for name in [BRIDGE,SCRIPT]:
        subprocess.run([str(compiler),name,'-f=TESV_Papyrus_Flags.flg',
                        '-i='+str(src)+';'+str(inc),'-o='+str(dest),'-op'],check=True,cwd=WORK,timeout=60)
    pex=dest/(SCRIPT+'.pex')
    buf=pex.read_bytes()
    def encoded(value):
        data=value.encode('utf8')
        return s.pack('>H',len(data))+data
    for key,value in literals.items():
        assert buf.count(encoded(key))==1,key
        buf=buf.replace(encoded(key),encoded(value))
    pex.write_bytes(buf)
    for name in [BRIDGE,SCRIPT]:
        # PEX normally embeds the local account and machine names.
        compiled=dest/(name+'.pex')
        data=compiled.read_bytes()
        assert data[:4]==bytes.fromhex('fa57c0de')
        pos=16
        pos+=2+s.unpack_from('>H',data,pos)[0]
        after=pos
        for _ in range(2):
            after+=2+s.unpack_from('>H',data,after)[0]
        compiled.write_bytes(data[:pos]+encoded('ArcaneSeal')+encoded('Build')+data[after:])
        subprocess.run([str(compiler.with_name('PapyrusAssembler.exe')),name,'-D'],
                       cwd=dest,check=True,timeout=30)
    shutil.copyfile(BASE/(SCRIPT+'.psc'),src/(SCRIPT+'.psc'))
    files=[ESP,'SEQ/ArcaneSeal.seq']
    for name in (BRIDGE,SCRIPT):files+=['Scripts/'+name+'.pex','Source/Scripts/'+name+'.psc']
    assets={'SKSE/Plugins/ArcaneSealUI.dll':WORK/'native'/'ArcaneSealUI.dll'}
    for name in ['index.html','seal.css','seal.js']:
        assets['PrismaUI/views/ArcaneSeal/'+name]=BASE/'ui'/name
    for target,source in assets.items():
        (stage/target).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,stage/target)
        files.append(target)
    for doc in DOCS:
        target='Docs/ArcaneSeal/'+doc
        (stage/target).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(BASE/doc,stage/target)
        files.append(target)
    archive=OUT/ARCHIVE
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as zf:
        for f in files:zf.write(stage/f,f)
    print(archive.name,hashlib.sha256(archive.read_bytes()).hexdigest())
    import sys
    for test,args in [('verify.py',[]),('check_flow.py',[])]:
        subprocess.run([sys.executable,'-B','-X','utf8',str(BASE/test),*args],cwd=BASE,check=True,timeout=45)

if __name__=='__main__':
    main()
