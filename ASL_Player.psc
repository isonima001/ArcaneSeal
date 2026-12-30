Scriptname ASL_Player extends ReferenceAlias

; A seal is attached to the extra data of one inventory copy. No edits to any
; source ARMO, ENCH, keyword, perk or vanilla magic effect. Storage is per seal.
Actor wearer
Armor pending
Armor[] sources
Armor[] looks
ObjectReference[] vaults
String[] oldNames
String[] tags
String[] visuals
Int sequence = 0
Int activeIndex = -1
Bool busy = False
Bool compensate = True
Spell lift
Float currentLift = 0.0
Bool ready = False
String feedback
ObjectReference station
Int session = 0

Form Function Own(Int localID)
    Return Game.GetFormFromFile(localID, "ArcaneSeal.esp")
EndFunction

Int Function Prompt(Int id, Float a = 0.0, Float b = 0.0)
    Message box = Own(id) as Message
    If box
        Return box.Show(a, b)
    EndIf
    Return -1
EndFunction

Function Setup()
    wearer = Game.GetPlayer()
    If !sources
        sources = new Armor[12]
        looks = new Armor[12]
        vaults = new ObjectReference[12]
        oldNames = new String[12]
        tags = new String[12]
        visuals = new String[12]
    EndIf
    lift = Own(0x802) as Spell
    RegisterForKey(65) ; Shift + F7
    RegisterForKey(64) ; Shift + F6
EndFunction

Function Prepare()
    Setup()
    session += 1
    busy = False
    station = None
    pending = None
    ready = False
    RemoveLift()
    currentLift = 0.0
    RegisterForSingleUpdate(1.5)
EndFunction

Event OnInit()
    Prepare()
    Debug.Notification("秘法铭刻已就绪。瞄准附魔台按 Shift + F7。")
EndEvent

Event OnPlayerLoadGame()
    Prepare()
EndEvent

Armor Function Body()
    Return wearer.GetWornForm(4) as Armor
EndFunction

Bool Function AtTable()
    If !station || station.IsDisabled() || wearer.IsInCombat() || wearer.GetDistance(station) > 250.0
        Return False
    EndIf
    Form bench = station.GetBaseObject()
    Return bench && (bench.HasKeywordString("WICraftingEnchanting") || bench.HasKeywordString("isEnchanting"))
EndFunction

Int Function RequiredLevel(Armor gear)
    ; Utility scripts and disenchant restrictions don't identify artifacts.
    ; Test the real source, never the pending cosmetic item.
    If gear.HasKeywordString("DaedricArtifact") || gear.HasKeywordString("VendorItemDaedricArtifact")
        Return 80
    EndIf
    If gear.GetEnchantment() || WornObject.GetEnchantment(wearer, 0, 4)
        Return 50
    EndIf
    Return 25
EndFunction

Function InspectTier()
    Armor gear = Body()
    If !gear
        Debug.MessageBox("请先穿上躯干部位的装备。其他部位可在铭刻界面查看附魔要求。")
        Return
    EndIf
    Int req = RequiredLevel(gear)
    String nl = "\n"
    String report = "秘法铭刻 0.2.1  ·  " + gear.GetName() + nl
    report += "需要附魔 " + req + " 级，当前基础等级 " + (wearer.GetBaseActorValue("Enchanting") as Int) + "。"
    If req == 80
        If gear.HasKeywordString("DaedricArtifact")
            report += nl + "依据为神器标签 DaedricArtifact。"
        Else
            report += nl + "依据为神器标签 VendorItemDaedricArtifact。"
        EndIf
    ElseIf req == 50
        If gear.GetEnchantment()
            report += nl + "这件装备自带附魔。"
        Else
            report += nl + "当前穿着的这一件有玩家附魔。"
        EndIf
    Else
        report += nl + "普通装备，未检测到附魔或神器标签。"
    EndIf
    ; Old signals are shown only on request. They never gate a seal.
    String[] attached = PO3_SKSEFunctions.GetScriptsAttachedToForm(gear)
    If attached.Length > 0
        report += nl + "脚本数 " + attached.Length + "，首项 " + attached[0] + "（不计入门槛）。"
    EndIf
    If gear.HasKeywordString("MagicDisallowEnchanting")
        report += nl + "带禁止再附魔标签（不计入门槛）。"
    EndIf
    Debug.MessageBox(report)
EndFunction

Int Function FreeSlot()
    Int i = 0
    While i < sources.Length
        If !sources[i] && !looks[i] && (!vaults[i] || vaults[i].GetNumItems() == 0)
            Return i
        EndIf
        i += 1
    EndWhile
    Return -1
EndFunction

Function RemoveLift()
    If lift && wearer.HasSpell(lift)
        wearer.RemoveSpell(lift)
    EndIf
EndFunction

Bool Function Refresh()
    If SKSE.GetPluginVersion("ArcaneSealUI") < 201
        Return False
    EndIf
    If !ready
        String previous = ""
        If activeIndex >= 0 && activeIndex < 12
            previous = visuals[activeIndex]
        EndIf
        ready = ASL_Native.Reset(previous)
        If !ready
            Return False
        EndIf
        activeIndex = -1
    EndIf
    Float diff = ASL_Native.Sync(sources, looks, tags, oldNames, vaults)
    If diff < 0.0
        ready = False
        Return False
    EndIf
    If !compensate
        diff = 0.0
    EndIf
    If diff != currentLift || (diff > 0.0 && !wearer.HasSpell(lift))
        RemoveLift()
        currentLift = diff
        If lift && diff > 0.0
            lift.SetNthEffectMagnitude(0, diff)
            wearer.AddSpell(lift, False)
        EndIf
    EndIf
    Return True
EndFunction

Event OnObjectEquipped(Form base, ObjectReference ref)
    If base as Armor
        RegisterForSingleUpdate(0.25)
    EndIf
EndEvent

Event OnObjectUnequipped(Form base, ObjectReference ref)
    If base as Armor
        RegisterForSingleUpdate(0.25)
    EndIf
EndEvent

Event OnUpdate()
    If busy
        Return
    EndIf
    busy = True
    If Refresh()
        If ASL_Native.Active()
            RegisterForSingleUpdate(3.0)
        EndIf
    ElseIf SKSE.GetPluginVersion("ArcaneSealUI") >= 201
        RegisterForSingleUpdate(3.0)
    EndIf
    busy = False
EndEvent

Function ClearEntry(Int slot)
    sources[slot] = None
    looks[slot] = None
    oldNames[slot] = ""
    tags[slot] = ""
    visuals[slot] = ""
EndFunction

Bool Function Unseal(Int slot)
    ObjectReference box = vaults[slot]
    Armor style = looks[slot]
    If !box || !style || box.GetItemCount(style) != 1
        feedback = "找不到封存的装备，已保留记录。请检查原服装插件。"
        Return False
    EndIf
    Int before = wearer.GetItemCount(style)
    box.RemoveItem(style, 1, True, wearer)
    If box.GetItemCount(style) != 0 || wearer.GetItemCount(style) <= before
        feedback = "未能取回装备，已保留记录。请检查背包。"
        Return False
    EndIf
    Bool restored = False
    If sources[slot] && SKSE.GetPluginVersion("ArcaneSealUI") >= 200
        restored = ASL_Native.Restore(sources[slot], tags[slot], oldNames[slot])
    EndIf
    feedback = "已解封，取回「" + style.GetName() + "」。"
    If !restored
        feedback += "原装备不在背包或标记已变更，名称未恢复。"
    EndIf
    ClearEntry(slot)
    Return True
EndFunction

Bool Function Bind()
    Int slot = FreeSlot()
    If slot < 0
        feedback = "已达到 12 件封印的上限，请先解除一件。"
        Return False
    EndIf
    Armor gear = ASL_Native.Selected(0) as Armor
    Armor style = ASL_Native.Selected(1) as Armor
    Form fuel = ASL_Native.Selected(2)
    feedback = "背包或条件已改变，请重新选择。"
    If !gear || !style || !fuel || gear == style
        Return False
    EndIf
    If gear.GetSlotMask() == 0 || gear.GetSlotMask() != style.GetSlotMask()
        feedback = "原装备与外观占用的部位需要完全一致。"
        Return False
    EndIf
    If !vaults[slot]
        vaults[slot] = wearer.PlaceAtMe(Own(0x801), 1, True, True)
    EndIf
    ObjectReference box = vaults[slot]
    If !box || box.GetNumItems() != 0
        feedback = "铭刻匣不可用，未消耗物品。"
        Return False
    EndIf
    If !AtTable() || wearer.GetItemCount(style) != 1 || wearer.IsEquipped(style) || wearer.GetItemCount(fuel) < 1 || wearer.GetItemCount(gear) < 1
        Return False
    EndIf
    If !ASL_Native.Validate(wearer.GetBaseActorValue("Enchanting") as Int, slot)
        feedback = "所选装备、等级、外观模型或灵魂石已不可用。未消耗物品。"
        Return False
    EndIf
    ; Journal before escrow. Never discard a nonempty vault on a failed return.
    sequence += 1
    tags[slot] = "[AS-" + sequence + "] "
    oldNames[slot] = ASL_Native.Original()
    sources[slot] = gear
    looks[slot] = style
    visuals[slot] = ""
    wearer.RemoveItem(style, 1, True, box)
    If box.GetItemCount(style) != 1
        If box.GetNumItems() == 0
            ClearEntry(slot)
        EndIf
        feedback = "无法封存这件装备，未消耗灵魂石。"
        Return False
    EndIf
    If !ASL_Native.Mark(tags[slot])
        If Unseal(slot)
            feedback = "无法单独标记原装备，已退回装备。未消耗灵魂石。"
        EndIf
        Return False
    EndIf
    Int was = wearer.GetItemCount(fuel)
    If was > 0
        wearer.RemoveItem(fuel, 1, True)
    EndIf
    If was <= 0 || wearer.GetItemCount(fuel) != was - 1
        If Unseal(slot)
            feedback = "灵魂石无法使用，封印已撤销。"
        EndIf
        Return False
    EndIf
    feedback = "已将「" + style.GetName() + "」铭刻于「" + oldNames[slot] + "」。"
    Return True
EndFunction

Function Ritual()
    station = Game.GetCurrentCrosshairRef()
    If !AtTable()
        Debug.Notification("靠近并瞄准奥术附魔台，然后按 Shift + F7。")
        Return
    EndIf
    If !Refresh() || !ASL_Native.Begin()
        Debug.Notification("无法打开铭刻台，请检查 ArcaneSealUI、PrismaUI 和 DAVE。")
        Return
    EndIf
    Int thisSession = session
    ASL_Native.Publish(wearer.GetBaseActorValue("Enchanting") as Int, "", False, True)
    Int requestID = -1
    While requestID >= -1 && thisSession == session
        Utility.WaitMenuMode(0.10)
        If thisSession != session
            Return
        EndIf
        requestID = ASL_Native.Next()
        If requestID >= 0
            If !AtTable()
                requestID = -2
                Debug.Notification("已离开附魔台或进入战斗，操作取消。")
            Else
                Bool success = False
                feedback = ""
                If requestID == 12
                    success = Bind()
                ElseIf requestID < 12 && tags[requestID] != ""
                    success = Unseal(requestID)
                EndIf
                If !Refresh()
                    requestID = -3
                Else
                    ASL_Native.Publish(wearer.GetBaseActorValue("Enchanting") as Int, feedback, success, False)
                EndIf
            EndIf
        ElseIf requestID == -1 && wearer.IsInCombat()
            requestID = -2
        EndIf
    EndWhile
    ASL_Native.Close()
    If requestID == -3
        Debug.Notification("铭刻界面启动失败，请检查界面文件和外观框架。")
    EndIf
EndFunction

Function Manage()
    Int i = 0
    Int count = 0
    While i < sources.Length
        If tags[i] != ""
            count += 1
        EndIf
        i += 1
    EndWhile
    Int choice = Prompt(0x813, count)
    If choice == 0
        i = 0
        While i < sources.Length
            If tags[i] != ""
                String description = tags[i]
                If looks[i]
                    description += looks[i].GetName()
                EndIf
                If sources[i]
                    description += "  ←  " + sources[i].GetName()
                EndIf
                Debug.MessageBox(description)
                Int reply = Prompt(0x814, i + 1)
                If reply == 0
                    Unseal(i)
                    Debug.MessageBox(feedback)
                    Return
                ElseIf reply != 1
                    Return
                EndIf
            EndIf
            i += 1
        EndWhile
        Debug.Notification("没有更多封印。")
    ElseIf choice == 1
        compensate = !compensate
        If compensate
            Debug.Notification("已开启负重补偿。")
        Else
            Debug.Notification("已关闭负重补偿。")
        EndIf
    ElseIf choice == 2
        Return
    ElseIf choice == 3
        ready = False
    ElseIf choice == 4
        InspectTier()
    EndIf
EndFunction

Event OnKeyDown(Int code)
    If busy || Utility.IsInMenuMode() || wearer.IsInCombat() || !Game.IsActivateControlsEnabled()
        Return
    EndIf
    If !Input.IsKeyPressed(42) && !Input.IsKeyPressed(54)
        Return
    EndIf
    busy = True
    If code == 65
        Ritual()
    ElseIf code == 64
        Manage()
    EndIf
    station = None
    busy = False
    RegisterForSingleUpdate(0.25)
EndEvent
