#include <RE/Skyrim.h>
#include <SKSE/SKSE.h>
#include "RuntimeAPI.h"
#include "json.hpp"
#include <fstream>
#include <deque>

// NG declares this ctor but does not define it. In 1.5.97 the list is
// a pair of null pointers and an unlocked BSReadWriteLock. Add initializes presence.
static_assert(sizeof(RE::ExtraDataList)==0x18);
RE::BaseExtraList::~BaseExtraList() = default; // construction unwind only, live lists belong to the engine
RE::ExtraDataList::ExtraDataList() = default;

namespace {
using A = RE::TESObjectARMO;
using X = RE::ExtraDataList;
using F = RE::TESForm;
using S = RE::BSFixedString;
using Tag = RE::StaticFunctionTag;
using Json = nlohmann::json;
using UI = arcane::Workbench;
using PrismaView = arcane::View;
constexpr int limit = 12;
constexpr unsigned gems[] = {0x2E4F3, 0x2E4FB, 0x2E4FF};
auto player() { return RE::PlayerCharacter::GetSingleton(); }
auto dav() { return arcane::wardrobe(); }
UI* ui = nullptr;
PrismaView view{};
std::atomic<PrismaView> loaded{0};
std::mutex inputLock;
std::deque<std::string> input;
std::ofstream logfile;
void trace(const std::string& line) {
    if (logfile.is_open()) logfile << line << std::endl;
}
std::string payload;
bool acknowledged = false, open = false, visible = false, inFlight = false;
int generation = 0, ticks = 0;
struct Binding {
    A *source{}, *style{};
    std::string tag, original;
    bool stored{}, found{}, worn{};
};
std::array<Binding,limit> bindings;
std::array<std::string,limit> registered;
std::array<bool,limit> applied{};
std::string key(int i) { return std::format("ASL_UI_{:02}", i); }
std::string dump(const Json& j) { return j.dump(-1,' ',false,Json::error_handler_t::replace); }
std::string label(F* f) { return f && f->GetName() ? f->GetName() : ""; }
unsigned mask(A* a) { return a ? static_cast<unsigned>(a->GetSlotMask()) : 0; }
bool worn(X* x) { return x && (x->HasType<RE::ExtraWorn>() || x->HasType<RE::ExtraWornLeft>()); }
std::string id(F* f) {
    if (!f || !f->GetFile(0) || (f->GetFormID() >> 24) == 0xFF) return {};
    auto file = f->GetFile(0);
    return std::format("{}|{:X}",file->fileName, f->GetFormID() & (file->IsLight() ? 0xfffu : 0xffffffu));
}
int tier(A* a, X* x) {
    if (a->HasKeywordString("DaedricArtifact") || a->HasKeywordString("VendorItemDaedricArtifact")) return 80;
    auto e = x ? x->GetByType<RE::ExtraEnchantment>() : nullptr;
    return a->formEnchanting || (e && e->enchantment) ? 50 : 25;
}
bool drawable(A* a) {
    auto p = player();
    if (!a || !mask(a) || id(a).empty() || !p->GetActorBase() || !p->GetRace()) return false;
    auto sex = static_cast<unsigned>(p->GetActorBase()->GetSex());
    if (sex > 1) return false;
    for (auto aa : a->armorAddons) {
        if (!aa || !aa->IsValidRace(p->GetRace()) || id(aa).empty()) continue;
        auto path = aa->bipedModels[sex].GetModel();
        if (path && *path) return true;
    }
    return false;
}
// Target the original ARMA records, never a blanket override for the whole body.
bool variant(int slot, A* a, A* b) {
    if (!dav() || !dav()->IsReady() || !a || !b || !mask(a) || mask(a)!=mask(b)) return false;
    auto identity = id(a) + ">" + id(b);
    if (identity == registered[slot]) return true;
    if (!drawable(a) || !drawable(b)) return false;
    Json addons = Json::array(), mapping = Json::object();
    for (auto to : b->armorAddons) {
        auto spec = id(to);
        if (!spec.empty()) addons.push_back(id(b)+"|"+spec);
    }
    for (auto from : a->armorAddons) {
        auto spec = id(from);
        if (!spec.empty()) mapping[spec] = addons;
    }
    if (addons.empty() || mapping.empty()) return false;
    auto json = dump(Json{{"displayName","秘法铭刻 · "+label(b)},{"replaceByForm",mapping}});
    if (!dav()->RegisterVariantJson(key(slot).c_str(),json.c_str())) {trace("DAVE registration failed");return false;}
    trace(std::format("Registered {} for {:08X} -> {:08X}",key(slot),a->GetFormID(),b->GetFormID()));
    registered[slot] = identity;
    return true;
}
void forget(int i) {
    if (registered[i].empty() && !applied[i]) return;
    if (dav() && dav()->IsReady()) {
        auto k=key(i);
        if (applied[i]) dav()->RemoveVariantOverride(player(),k.c_str());
        dav()->DeleteVariant(k.c_str());
    }
    registered[i].clear();
    applied[i]=false;
}
std::string nameOf(A* a, X* x) {
    auto name = x ? x->GetDisplayName(a) : nullptr;
    return name && *name ? name : label(a);
}
// No ExtraDataList is retained for dereferencing between calls. Resolve the
// original list again, including its identity, before tagging an individual.
struct Row {
    unsigned form{};
    uintptr_t token{};
    unsigned enchant{};
    float health{};
    std::string name;
    int n{}, total{}, level{};
    bool equipped{}, quest{}, stackLocked{};
    bool operator==(const Row&) const = default;
};
std::vector<Row> rows;
std::array<int,3> selected{-1,-1,-1};
template <class Fn>
void visit(unsigned filter, Fn fn) {
    auto inventory = player()->GetInventory([filter](RE::TESBoundObject& obj) {
        return filter ? obj.GetFormID()==filter : (obj.IsArmor() || obj.IsSoulGem());
    });
    for (auto& [obj,data] : inventory) {
        auto& [n,entry] = data;
        if (n<=0 || !entry) continue;
        auto a = obj->As<A>();
        if (!a && !obj->IsSoulGem()) continue;
        if (a && ((a->formFlags & A::RecordFlags::kNonPlayable) || !mask(a))) continue;
        if (label(obj).empty()) continue;
        const bool quest = entry->IsQuestObject();
        if (!a) {
            Row r{};
            r.form=obj->GetFormID(); r.name=label(obj); r.n=r.total=n; r.quest=quest;
            fn(r,nullptr,nullptr);
            continue;
        }
        auto emit = [&](X* x,int count) {
            Row r{};
            r.form=obj->GetFormID(); r.name=nameOf(a,x); r.n=count; r.total=n;
            r.equipped=worn(x); r.quest=quest; r.level=tier(a,x);
            r.token=reinterpret_cast<uintptr_t>(x);
            if (x) {
                if (auto e=x->GetByType<RE::ExtraEnchantment>(); e && e->enchantment) r.enchant=e->enchantment->GetFormID();
                if (auto h=x->GetByType<RE::ExtraHealth>()) r.health=h->health;
                if (auto t=x->GetByType<RE::ExtraTextDisplayData>(); t && (t->ownerQuest || t->displayNameText)) r.quest=true;
                if (x->GetExtraTextDisplayData()!=x->GetByType<RE::ExtraTextDisplayData>()) r.quest=true;
                if (count>1) for (auto& extra : *x) if (extra.GetType()!=RE::ExtraDataType::kCount) r.stackLocked=true;
            }
            fn(r,a,x);
        };
        int left=n;
        if (entry->extraLists) for (auto x : *entry->extraLists) {
            if (!x || left<=0) continue;
            int count=x->GetCount();
            if (count<1 || count>left) { left=0; break; }
            emit(x,count);
            left-=count;
        }
        if (left>0) emit(nullptr,left);
    }
}
bool gem(unsigned form) { return std::ranges::find(gems,form)!=std::end(gems); }
// ARMO includes clothing and jewelry. Only the cosmetic copy enters escrow.
bool sourceOK(const Row& r, A* a) {
    return a && !r.stackLocked && !r.quest && !r.name.starts_with("[AS-");
}
bool styleOK(const Row& r, A* a) {
    return sourceOK(r,a) && r.total==1 && !r.equipped;
}
bool setName(A* a, X* x, const std::string& name, int count) {
    auto changes=player()->GetInventoryChanges();
    if (!changes || name.empty() || name.size()>1024) return false;
    if (!x || count>1) {
        RE::InventoryEntryData* entry=nullptr;
        if (changes->entryList) for (auto e:*changes->entryList) if (e && e->object==a) { entry=e; break; }
        if (!entry) {
            if (x) return false;
            entry=new RE::InventoryEntryData(a,0);
            changes->AddEntryData(entry);
        }
        // Split only an unmodified stack. countDelta is the total, not the
        // unmarked remainder. Adding a list does not spawn or consume an ARMO.
        if (x) x->SetCount(static_cast<uint16_t>(count-1));
        x=new X();
        entry->AddExtraList(x);
    }
    auto t=x->GetByType<RE::ExtraTextDisplayData>();
    if (x->GetExtraTextDisplayData()!=t || (t && (t->ownerQuest || t->displayNameText))) return false;
    if (t) t->SetName(name.c_str());
    else x->Add(new RE::ExtraTextDisplayData(name.c_str()));
    changes->changed=true;
    player()->AddChange(RE::TESObjectREFR::ChangeFlags::kInventory);
    return nameOf(a,x).starts_with(name);
}
bool Restore(Tag*, A* a, S tag, S original) {
    if (!a || tag.empty() || original.empty()) return false;
    X* match=nullptr;
    int found=0;
    visit(a->GetFormID(),[&](const Row& r,A*,X* x){
        if (r.name.starts_with(tag.c_str())) { found+=r.n; match=x; }
    });
    return found==1 && match && setName(a,match,original.c_str(),1);
}

void Close(Tag*) {
    if (open) trace(acknowledged?"Closing workbench":"Closed before UI acknowledged");
    if (ui && view && ui->IsValid(view)) {
        if (ui->HasFocus(view)) ui->Unfocus(view);
        ui->Hide(view);
    }
    open=false; visible=false; inFlight=false;
    rows.clear(); payload.clear(); selected.fill(-1);
    std::scoped_lock lock(inputLock);
    input.clear();
}
bool Reset(Tag*, S legacy) {
    Close(nullptr);
    bindings={}; registered={}; applied={};
    if (!dav() || !dav()->IsReady()) return false;
    if (std::string_view(legacy.c_str()).starts_with("ASL_"))
        dav()->RemoveVariantOverride(player(),legacy.c_str());
    // DAVE may restore overrides from its co-save even before our first scan.
    bool changed=false;
    for (int i=0; i<limit; i++) changed |= dav()->DeleteVariant(key(i).c_str());
    if (changed) dav()->RefreshActor(player());
    trace("DAVE initialized, ready to restore equipped seals");
    return true;
}
float Sync(Tag*, std::vector<A*> sources, std::vector<A*> looks, std::vector<S> tags,
           std::vector<S> names, std::vector<RE::TESObjectREFR*> boxes) {
    if (sources.size()!=limit || looks.size()!=limit || tags.size()!=limit || names.size()!=limit ||
        boxes.size()!=limit || !dav() || !dav()->IsReady()) return -1.f;
    bool any=false;
    for (int i=0; i<limit; i++) {
        auto& b=bindings[i];
        b={sources[i],looks[i],tags[i].c_str(),names[i].c_str()};
        if (b.tag.empty()) { forget(i); continue; }
        any=true;
        if (boxes[i] && b.style) {
            auto counts=boxes[i]->GetInventoryCounts();
            b.stored=counts[b.style]==1;
        }
    }
    if (!any) return 0.f;
    // Walk only changed, tagged copies on equipment events, not every base item.
    auto changes=player()->GetInventoryChanges();
    if (changes && changes->entryList) for (auto e:*changes->entryList) {
        if (!e || !e->object || !e->extraLists) continue;
        for (auto& b:bindings) {
            if (b.tag.empty() || b.source!=e->object) continue;
            for (auto x:*e->extraLists) {
                if (!x || !x->HasType<RE::ExtraTextDisplayData>() || !nameOf(b.source,x).starts_with(b.tag)) continue;
                b.found=true; b.worn|=worn(x);
            }
        }
    }
    float lift=0.f;
    for (int i=0; i<limit; ++i) if (applied[i] && (!bindings[i].worn || !bindings[i].stored)) forget(i);
    for (int i=0; i<limit; ++i) {
        auto& b=bindings[i];
        if (!b.worn || !b.stored || !variant(i,b.source,b.style)) continue;
        if (!applied[i]) {
            applied[i]=dav()->ApplyVariantOverride(player(),key(i).c_str(),true);
            trace(std::format("DAVE apply {} returned {}",key(i),applied[i]));
        }
        if (applied[i]) lift+=std::max(0.f,b.source->weight-b.style->weight);
    }
    return lift;
}
bool Active(Tag*) { return std::ranges::any_of(applied,[](bool b){return b;}); }

void listen(const char* arg) {
    if (!arg || std::strlen(arg)>256) return;
    std::scoped_lock lock(inputLock);
    if (input.size()<4) input.emplace_back(arg);
}
bool Begin(Tag*) {
    if (!ui) ui=arcane::workbench();
    if (!ui || ui->HasAnyActiveFocus() || !dav() || !dav()->IsReady()) {
        trace("UI unavailable, focus occupied or DAVE not ready");
        return false;
    }
    trace("Opening workbench");
    if (!view || !ui->IsValid(view)) {
        loaded=0;
        view=ui->CreateView("ArcaneSeal/index.html",[](PrismaView v){ loaded.store(v); });
        if (!view) return false;
        ui->RegisterJSListener(view,"aslAction",listen);
        // The HTML starts hidden until the inventory is delivered.
    }
    ticks=0; acknowledged=false; open=true; visible=false;
    return true;
}
void Publish(Tag*, int skill, S message, bool success, bool fresh) {
    if (!open) return;
    rows.clear(); selected.fill(-1);
    Json items=Json::array(), seals=Json::array();
    visit(0,[&](const Row& r,A* a,X*) {
        Json item={{"id",rows.size()},{"base",r.form},{"name",r.name},{"n",r.n},{"total",r.total},
                   {"worn",r.equipped},{"locked",r.quest || r.stackLocked},{"level",r.level},{"mask",mask(a)}};
        if (a) {
            item["kind"]=a->IsHeavyArmor() ? "重甲" : a->IsLightArmor() ? "轻甲" : "衣饰";
            item["armor"]=a->armorRating/100.f;
            item["weight"]=a->weight;
            item["sealed"]=r.name.starts_with("[AS-");
            item["model"]=drawable(a);
            item["source"]=sourceOK(r,a);
            item["style"]=styleOK(r,a);
        } else {
            item["kind"]="灵魂石";
            item["fuel"]=gem(r.form) && !r.quest;
        }
        items.push_back(std::move(item));
        rows.push_back(r);
    });
    for (int i=0; i<limit; ++i) {
        auto& b=bindings[i];
        if (!b.tag.empty()) seals.push_back({{"slot",i},{"name",b.original},{"style",label(b.style)},
            {"mask",mask(b.source)},{"stored",b.stored},{"found",b.found},{"worn",b.worn},{"tag",b.tag}});
    }
    payload=dump(Json{{"revision",++generation},{"skill",skill},{"message",message.c_str()},
        {"success",success},{"fresh",fresh},{"items",std::move(items)},{"seals",std::move(seals)}});
    inFlight=false;
    { std::scoped_lock lock(inputLock); input.clear(); }
    trace(std::format("Inventory revision {} with {} rows, success={}",generation,rows.size(),success));
    if (visible) ui->InteropCall(view,"aslReceive",payload.c_str());
}
// JS only submits row indices for one revision. The Papyrus stack consumes
// them serially and rechecks ownership, the workbench and skill before use.
int Next(Tag*) {
    if (!open || !ui || !ui->IsValid(view)) return -2;
    if (!visible) {
        if (++ticks>80) return -3;
        if (loaded.load()!=view || payload.empty()) return -1;
        ui->Show(view);
        ui->InteropCall(view,"aslReceive",payload.c_str());
        if (!ui->Focus(view,false)) {trace("Focus refused");return -3;}
        visible=true; ticks=0;
        return -1;
    }
    if (!ui->HasFocus(view) || ui->IsHidden(view)) return -2;
    std::string data;
    { std::scoped_lock lock(inputLock);
      if (!input.empty()) {data=std::move(input.front()); input.pop_front();}
    }
    if (!acknowledged && ++ticks>50) return -3;
    if (data.empty() || inFlight) return -1;
    auto j=Json::parse(data,nullptr,false);
    auto get=[&](const char* field) -> int {
        if (!j.is_object() || !j.contains(field) || !j[field].is_number_integer()) return -1;
        auto value=j[field].get<int64_t>();
        return value>=0 && value<=INT_MAX ? static_cast<int>(value) : -1;
    };
    if (get("rev")!=generation) return -1;
    int op=get("op");
    if (op==0) return -2;
    if (op==4) { trace("UI ready"); acknowledged=true; return -1; }
    inFlight=true;
    if (op==1) {
        selected={get("a"),get("b"),get("g")};
        for (int n:selected) if (n<0 || n>=int(rows.size())) return 13;
        return 12;
    }
    int n=get("slot");
    if (op==2 && n>=0 && n<limit && !bindings[n].tag.empty()) return n;
    return 13;
}
F* Selected(Tag*,int which) {
    if (!inFlight || which<0 || which>2 || selected[which]<0 || selected[which]>=int(rows.size())) return nullptr;
    return F::LookupByID(rows[selected[which]].form);
}
S Original(Tag*) {
    return Selected(nullptr,0) ? S(rows[selected[0]].name.c_str()) : S("");
}
bool Validate(Tag*, int skill, int slot) {
    if (slot<0 || slot>=limit || !bindings[slot].tag.empty()) return false;
    for (int i=0; i<3; ++i) if (!Selected(nullptr,i)) return false;
    auto& src=rows[selected[0]]; auto& look=rows[selected[1]]; auto& stone=rows[selected[2]];
    if (src.form==look.form || !gem(stone.form) || src.level>skill) return false;
    A *a=nullptr,*b=nullptr; bool fuel=false;
    visit(src.form,[&](const Row& r,A* item,X*){ if (src==r && sourceOK(r,item)) a=item; });
    visit(look.form,[&](const Row& r,A* item,X*){ if (look==r && styleOK(r,item)) b=item; });
    visit(stone.form,[&](const Row& r,A* item,X*){ if (stone==r && !item && !r.quest) fuel=true; });
    return fuel && a && b && variant(slot,a,b);
}
bool Mark(Tag*, S prefix) {
    if (!Selected(nullptr,0) || !Selected(nullptr,1) || !std::string_view(prefix.c_str()).starts_with("[AS-")) return false;
    auto& src=rows[selected[0]];
    X* match=nullptr; A* a=nullptr;
    visit(src.form,[&](const Row& r,A* item,X* x){ if (src==r && sourceOK(r,item)) { a=item; match=x; } });
    return a && setName(a,match,std::string(prefix.c_str())+rows[selected[1]].name,src.n);
}
bool Register(RE::BSScript::IVirtualMachine* vm) {
#define ASL_BIND(f) vm->RegisterFunction(#f, "ASL_Native", f)
    ASL_BIND(Begin); ASL_BIND(Close); ASL_BIND(Publish); ASL_BIND(Next);
    ASL_BIND(Selected); ASL_BIND(Original); ASL_BIND(Validate); ASL_BIND(Mark);
    ASL_BIND(Restore); ASL_BIND(Sync); ASL_BIND(Reset); ASL_BIND(Active);
#undef ASL_BIND
    return true;
}
}

extern "C" __declspec(dllexport) bool SKSEAPI SKSEPlugin_Query(const SKSE::QueryInterface* skse, SKSE::PluginInfo* info) {
    info->infoVersion=SKSE::PluginInfo::kVersion;
    info->name="ArcaneSealUI"; info->version=201;
    return !skse->IsEditor() && skse->RuntimeVersion()==SKSE::RUNTIME_SSE_1_5_97;
}
extern "C" __declspec(dllexport) bool SKSEAPI SKSEPlugin_Load(const SKSE::LoadInterface* skse) {
    SKSE::Init(skse);
    if (auto dir=SKSE::log::log_directory()) logfile.open(*dir/"ArcaneSealUI.log",std::ios::trunc);
    trace("Arcane Seal 0.2.1 / SE 1.5.97");
    return SKSE::GetPapyrusInterface()->Register(Register) &&
        SKSE::GetMessagingInterface()->RegisterListener([](SKSE::MessagingInterface::Message* msg){
            if (msg->type==SKSE::MessagingInterface::kPreLoadGame || msg->type==SKSE::MessagingInterface::kNewGame)
                Close(nullptr);
        });
}
