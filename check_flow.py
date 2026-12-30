"""Exercise the actual ASL_Player instruction paths offline with mocked engine methods.
Only understands the opcodes used here. It does NOT run Skyrim, DAVE or SKSE.
"""
from pathlib import Path
from collections import Counter
import re
import operator
import shlex

root=Path(__file__).parent
path=root/'.build/mod021/Scripts/ASL_Player.disassemble.pas'
def decode(text):
    functions={}
    for name,body in re.findall(r'\.function (\w+)(.*?)\.endFunction',text,re.S):
        params=re.findall(r'\.param (\w+)',body)
        types=dict(re.findall(r'\.local (\S+) (\S+)',body))
        ops=[]
        labels={}
        for line in body.split('.code')[-1].split('.endCode')[0].splitlines():
            line=line.split(';@line')[0].strip()
            if not line:continue
            if line.endswith(':'):labels[line[:-1]]=len(ops)
            else:ops.append(shlex.split(line,posix=False))
        functions[name.lower()]=params,types,ops,labels
    return functions

ops={'CompareEQ':operator.eq,'CompareLT':operator.lt,'CompareGT':operator.gt,
     'CompareGTE':operator.ge,'CompareLTE':operator.le,'IAdd':operator.add,
     'ISubtract':operator.sub,'FSubtract':operator.sub,'Not':operator.not_,
     'StrCat':operator.add,'ArrayLength':len,'ArrayGetElement':operator.getitem,
     'ArrayCreate':lambda n:[None]*n,'Assign':lambda x:x}

class Simulation:
    procs=decode(path.read_text(encoding='utf-8-sig'))
    def __init__(self):
        self.data=dict(wearer='P',sources=None,looks=None,vaults=None,oldNames=None,tags=None,
                       visuals=None,pending=None,lift=None,activeIndex=-1,compensate=True,
                       busy=False,sequence=0,station='table',ready=True,currentLift=0.,feedback='',session=1)
        self.inv={'P':Counter(iron=2,dress=1,boots=1,silk=1)}
        self.inv['P'].update({0x2e4f3:2,0x2e4fb:1,0x2e4ff:1})
        self.pick=['iron','dress',0x2e4f3]
        self.slots=dict(iron=4,dress=4,boots=128,silk=128)
        self.skill=25
        self.required=25
        self.combat=False
        self.distance=30
        self.names={}
        self.keys=set()
        self.worn=set()
        self.bonus=False
        self.weight=0.
        self.fault=''
        self.requests=[]
        self.pages=[]
        self.opens=0
        self.closed=0
        self.call('Setup')
    def external(self,target,method,*args):
        if target=='self' and method.lower() in self.procs:return self.call(method,*args)
        if method in ('Notification','RegisterForKey','RegisterForSingleUpdate','WaitMenuMode'):return
        if method=='GetPlayer':return 'P'
        if method=='GetPluginVersion':return 201
        if method=='GetCurrentCrosshairRef':return 'table'
        if method=='GetBaseObject':return target
        if method=='GetDistance':return self.distance
        if method=='GetFormFromFile':return args[0]
        if method=='GetName':return target
        if method=='GetSlotMask':return self.slots[target]
        if method=='GetBaseActorValue':return self.skill
        if method=='IsInCombat':return self.combat
        if method=='IsDisabled':return False
        if method=='HasKeywordString':return target=='table' or args[0] in self.keys
        if method=='GetEnchantment':return False
        if method=='Begin':self.opens+=1;return True
        if method=='Publish':self.pages.append(args);return
        if method=='Next':
            if not self.requests:return -2
            n,items=self.requests.pop(0)
            self.pick=items
            return n
        if method=='Close':self.closed+=1;return
        if method=='Selected':return self.pick[args[0]]
        if method=='Original':return self.pick[0]
        if method=='Validate':return self.fault!='stale' and args[0]>=self.required and self.pick[2] in (0x2e4f3,0x2e4fb,0x2e4ff)
        if method=='Mark':
            if self.fault=='mark':return False
            self.names[self.pick[0]]=args[0]
            return True
        if method=='Restore':
            gear,tag,_=args
            if self.names.get(gear)!=tag:return False
            del self.names[gear];return True
        if method=='Sync':
            sources,looks,tags,orig,boxes=args
            return sum(29. if gear=='iron' else 3. for i,gear in enumerate(sources)
                       if gear in self.worn and self.names.get(gear)==tags[i] and self.inv[boxes[i]][looks[i]]==1)
        if method=='GetItemCount':return self.inv[target][args[0]]
        if method=='GetNumItems':return sum(self.inv[target].values())
        if method=='IsEquipped':return args[0] in self.worn
        if method=='PlaceAtMe':
            n='vault'+str(len(self.inv))
            self.inv[n]=Counter()
            return n
        if method=='RemoveItem':
            item,count,_,dest=args
            if (self.fault=='fuel' and not dest) or (self.fault=='transfer' and dest) or (self.fault=='return' and dest=='P'):return
            assert self.inv[target][item]>=count
            self.inv[target][item]-=count
            if dest:self.inv[dest][item]+=count
            return
        if method=='SetNthEffectMagnitude':self.weight=args[1];return
        if method=='HasSpell':return self.bonus
        if method in ('AddSpell','RemoveSpell'):self.bonus=(method=='AddSpell');return True
        raise ValueError((target,method,args))
    def call(self,name,*args):
        params,types,code,labels=self.procs[name.lower()]
        local=dict(zip(params,args))
        def val(arg):
            if arg in local:return local[arg]
            if arg in self.data:return self.data[arg]
            if arg.lower() in ('true','false','none','self'):return {'true':True,'false':False,'none':None,'self':'self'}[arg.lower()]
            if arg.startswith('"'):return arg[1:-1]
            return float(arg) if '.' in arg else int(arg)
        pc=0
        for _ in range(4000):
            if pc>=len(code):return
            op,*a=code[pc]
            pc+=1
            if op=='Return':return val(a[0]) if a else None
            if op.startswith('Jump'):
                if op=='Jump' or bool(val(a[0]))==(op=='JumpT'):pc=labels[a[-1]]
                continue
            if op=='ArraySetElement':
                val(a[0])[val(a[1])]=val(a[2])
                continue
            dest=a[0]
            if op=='ArrayFindElement':
                seq,dest,what,start=a
                out=val(seq).index(val(what)) if val(what) in val(seq) else -1
            elif op=='Cast':
                cast={'bool':bool,'string':str,'float':float,'int':int}.get(types.get(dest,'').lower(),lambda x:x)
                out=cast(val(a[1]))
            elif op.startswith('Call'):
                fn,obj=(a[0],val(a[1])) if op=='CallMethod' else (a[1],a[0].lower())
                dest=a[2]
                out=self.external(obj,fn,*map(val,a[3:]))
            else:out=ops[op](*map(val,a[1:]))
            (self.data if dest in self.data else local)[dest]=out
        raise RuntimeError(name)

def test():
    sim=Simulation()
    first=sim.pick[:]
    second=['boots','silk',0x2e4ff]
    sim.requests=[(12,first),(12,second),(0,None),(1,None)]
    sim.call('Ritual')
    assert sim.opens==sim.closed==1 and len(sim.pages)==5
    assert all(p[2] for p in sim.pages[1:]),sim.pages
    assert sim.inv['P']==Counter({'iron':2,'boots':1,'dress':1,'silk':1,0x2e4f3:1,0x2e4fb:1})
    assert not sim.names and sim.call('FreeSlot')==0
    print('PASS: one visit, two seals, two releases, exact gems, inventory restored')
    sim=Simulation()
    sim.worn={'iron','boots'}
    assert sim.call('Bind')
    sim.pick=second
    assert sim.call('Bind')
    sim.call('Refresh')
    assert sim.bonus and sim.weight==32.
    sim.worn.remove('boots')
    sim.call('Refresh')
    assert sim.weight==29.
    sim.data['compensate']=False
    sim.call('Refresh')
    assert not sim.bonus
    sim.fault='return'
    assert not sim.call('Unseal',1) and sim.data['looks'][1]=='silk'
    sim.fault=''
    assert sim.call('Unseal',1)
    assert sim.inv['P']['silk']==1 and not sim.data['looks'][1]
    print('PASS: simultaneous equipment, combined carry bonus, safe retrieval retries')
    for source,style,mask in [('mage_robe','dress',4),('magic_ring','silver_ring',64),('amulet','pendant',32)]:
        sim=Simulation()
        sim.slots.update({source:mask,style:mask})
        sim.inv['P'][source]=sim.inv['P'][style]=1
        sim.pick=[source,style,0x2e4fb]
        sim.worn.add(source)
        sim.required=50
        before=sim.inv['P'].copy()
        sim.skill=49
        assert not sim.call('Bind') and sim.inv['P']==before
        sim.skill=50
        assert sim.call('Bind') and sim.data['sources'][0]==source
        assert sim.inv['P'][source]==1 and sim.inv['P'][style]==0 and sim.worn=={source}
        assert sim.call('Unseal',0)
        before[0x2e4fb]-=1
        assert sim.inv['P']==before and not sim.names
    print('PASS: clothes, rings and amulets as sources, level gate, gem charge and unseal')
    for fault in ('stale','mark','fuel','transfer','combat','far','duplicate','equipped','wrongslot','same','level','empty','invalid','full'):
        sim=Simulation()
        sim.fault=fault
        if fault=='combat':sim.combat=True
        if fault=='far':sim.distance=251
        if fault=='duplicate':sim.inv['P']['dress']+=1
        if fault=='equipped':sim.worn.add('dress')
        if fault=='wrongslot':sim.pick[1]='silk'
        if fault=='same':sim.pick[1]='iron'
        if fault=='level':sim.required=50
        if fault=='empty':sim.inv['P'][0x2e4f3]=0
        if fault=='invalid':sim.pick[2]=123;sim.inv['P'][123]=1
        if fault=='full':sim.data['sources']=['used']*12
        orig=sim.inv['P'].copy()
        assert not sim.call('Bind'),fault
        assert sim.inv['P']==orig and not sim.names and not any(sim.data['looks']),fault
    print('PASS: 14 invalid or failed transactions preserve items and marks')
    for mask in [1<<n for n in range(31)]+[-2147483648,0x1003,384]:
        sim=Simulation()
        sim.slots['iron']=sim.slots['dress']=mask
        assert sim.call('Bind') and sim.call('Unseal',0)
    print('PASS: Papyrus accepts 32 single slot masks and two matching multi-slot examples')
if __name__=='__main__':test()
