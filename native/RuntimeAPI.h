// Arcane Seal. See LICENSE.txt for GPLv3 and the runtime permission.
#pragma once
#include <cstdint>
#include <Windows.h>

// MSVC x64 client declarations for the two public plugin protocols.
// Objects are borrowed. Never delete them or add a virtual destructor.
// Numbered slots preserve the order of unused methods in these API versions.
namespace arcane {
using View = std::uint64_t;
using Text = const char*;
using Listener = void (*)(Text);
static_assert(sizeof(void*) == 8);

class Workbench {
protected:
    ~Workbench() = default;
public:
    virtual View CreateView(Text, void (*)(View)) noexcept = 0;             // 0
private:
    virtual void slot01(View, Text, Listener) noexcept = 0;
public:
    virtual void InteropCall(View, Text, Text) noexcept = 0;
    virtual void RegisterJSListener(View, Text, Listener) noexcept = 0;
    virtual bool HasFocus(View) noexcept = 0;
    virtual bool Focus(View, bool, bool = false) noexcept = 0;
    virtual void Unfocus(View) noexcept = 0;
    virtual void Show(View) noexcept = 0;
    virtual void Hide(View) noexcept = 0;
    virtual bool IsHidden(View) noexcept = 0;                              // 9
private:
    virtual int slot10(View) noexcept = 0;
    virtual void slot11(View, int) noexcept = 0;
public:
    virtual bool IsValid(View) noexcept = 0;
private:
    virtual void slot13(View) noexcept = 0;
    virtual void slot14(View, int) noexcept = 0;
    virtual int slot15(View) noexcept = 0;
    virtual void slot16(View) noexcept = 0;
    virtual void slot17(View, bool) noexcept = 0;
    virtual bool slot18(View) noexcept = 0;
    virtual void slot19(View, float, float, unsigned, unsigned) noexcept = 0;
public:
    virtual bool HasAnyActiveFocus() noexcept = 0;                         // 20
};

inline Workbench* workbench() {
    // Prisma UI v1 has wire value zero. Only query an already loaded plugin.
    using Factory = void* (*)(std::uint8_t);
    const auto module = ::GetModuleHandleW(L"PrismaUI.dll");
    auto get = module ? reinterpret_cast<Factory>(::GetProcAddress(module, "RequestPluginAPI")) : nullptr;
    return get ? static_cast<Workbench*>(get(0)) : nullptr;
}

class Wardrobe {
protected:
    ~Wardrobe() = default;
public:
    virtual bool IsReady() = 0;
    virtual bool RegisterVariantJson(Text, Text) = 0;
    virtual bool DeleteVariant(Text) = 0;
private:
    virtual bool slot03(Text, Text) = 0;
public:
    virtual bool RefreshActor(RE::Actor*) = 0;
    virtual bool ApplyVariantOverride(RE::Actor*, Text, bool) = 0;
    virtual bool RemoveVariantOverride(RE::Actor*, Text) = 0;
};

inline Wardrobe* wardrobe() {
    // DAVE query 'DAVX'. A synchronous SKSE message returns a revision factory.
    static Wardrobe* service{};
    if (!service) {
        struct Reply { void* (*lookup)(unsigned); } reply{};
        static_assert(sizeof(Reply) == sizeof(void*));
        constexpr std::uint32_t query = 0x44415658;
        if (auto* bus = SKSE::GetMessagingInterface()) {
            bus->Dispatch(query, &reply, sizeof reply, "DynamicArmorVariants");
            if (reply.lookup) service = static_cast<Wardrobe*>(reply.lookup(1u));
        }
    }
    return service;
}
} // namespace arcane
