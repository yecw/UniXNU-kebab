// SPDX-License-Identifier: BSD-2-Clause-Patent
// Kebab 16K (XNU 8796 / iOS 16.7.16 20H392) board bridge for the original
// display stack: original IOMobileGraphicsFamily + IOSurface + IOGPUFamily,
// with UniXNU GopFramebuffer's NativeLegacyDisplay using the firmware GOP.
// Reference: perseus-ios16-port/package/PerseusGopDisplay.cpp (20H392 GOP
// bridge) and UniXNU/UniXNU drivers/GopFramebuffer; kebab ADT already carries
// /arm-io/kebab-display (device_type=display-subsystem).
#include <IOKit/IOLib.h>
#include <IOKit/IOService.h>
#include <IOKit/IODeviceMemory.h>
#include <IOKit/IOMemoryDescriptor.h>
#include <IOKit/IOUserClient.h>
#include <IOKit/IORegistryEntry.h>
#include <IOKit/IODeviceTreeSupport.h>
#include <libkern/c++/OSArray.h>
#include <libkern/c++/OSData.h>
#include <libkern/c++/OSDictionary.h>
#include <libkern/c++/OSMetaClass.h>
#include <libkern/c++/OSNumber.h>
#include <libkern/c++/OSString.h>
#include <libkern/c++/OSSymbol.h>
#include <pexpert/pexpert.h>
#include <mach/kmod.h>
#include <kern/thread.h>
#include <kern/task.h>
#include <sys/proc.h>

extern "C" kmod_info_t g_kernel_kmod_info;
extern "C" void native_legacy_display_static_init(void) __asm__("__GLOBAL__sub_I_NativeLegacyDisplay.cpp");
extern "C" IOService *native_legacy_display_allocate(void);
extern "C" boolean_t PE_parse_boot_argn(const char *, void *, int);
extern kern_return_t OSKextLoadKextWithIdentifier(const char *);
extern "C" volatile uint64_t native_legacy_c2_stats[8];

static volatile uint32_t g_load_kr[3] = { 0xdead, 0xdead, 0xdead };
static volatile uint32_t g_surface_root_seen = 0, g_display_allocated = 0, g_display_started = 0;
static volatile uint32_t g_registered = 0, g_clients = 0, g_swaps = 0, g_swap_rejects = 0, g_surface_rejects = 0;
static volatile uint64_t g_last_client = 0, g_last_client_vptr = 0;
static volatile uint32_t g_content_frames = 0, g_blank_frames = 0, g_retirements = 0;

// Kebab boot args are already at 606/608 bytes (Darwin 22 limit). The legacy
// display flags below are fixed for this migration candidate and are supplied
// only when the corresponding boot arg is absent.
extern "C" boolean_t kebab_parse_boot_argn(const char *key, void *ptr, int maxlen)
{
    if (PE_parse_boot_argn(key, ptr, maxlen)) return TRUE;
    if (!key || !ptr || maxlen < (int)sizeof(uint32_t)) return FALSE;
    static const struct { const char *name; uint32_t value; } defaults[] = {
        { "offline-legacy-register", 1 }, { "offline-legacy-pm", 1 },
        { "offline-legacy-phase", 4 }, { "offline-legacy-validate", 1 },
        { "offline-legacy-transfer", 1 }, { "offline-legacy-cpu-present", 1 },
        { "offline-legacy-gop", 1 }, { "vsync", 60 }, { "vsync-fixed", 1 },
        { "early-retire", 1 },
    };
    for (unsigned i = 0; i < sizeof(defaults) / sizeof(defaults[0]); ++i) {
        if (!strcmp(key, defaults[i].name)) {
            uint32_t value = defaults[i].value;
            memcpy(ptr, &value, sizeof(value));
            return TRUE;
        }
    }
    return FALSE;
}

// GopFramebuffer board observation hooks. Logs are bounded; CPU presentation
// is used (no GPU handoff / DPU scanout yet).
extern "C" {
__attribute__((noreturn)) void native_legacy_backend_guard(unsigned slot, void *obj, void *caller)
{
    panic("KebabGopDisplay: unimplemented IOMobileFramebufferLegacy leaf slot %u obj=%p caller=%p", slot, obj, caller);
}
bool native_legacy_gop_mapping_observed(IOService *, IOMemoryMap *, uint32_t w, uint32_t h)
{
    IOLog("KEBAB GOPDISP: GOP mapped %ux%u\n", w, h);
    return true;
}
void native_legacy_registration_observed(IOService *disp)
{
    g_registered++;
    IOLog("KEBAB GOPDISP: IOMobileFramebufferLegacy registered (%p)\n", disp);
}
void native_legacy_swap_stage(unsigned) {}
void native_legacy_client_enter(task_t, uint32_t) {}
void native_legacy_client_observed(IOReturn rc, IOUserClient *c)
{
    g_clients++;
    uint64_t vptr = c ? *(volatile uint64_t *)(const void *)c : 0;
    if (c) { g_last_client = (uint64_t)(uintptr_t)c; g_last_client_vptr = vptr; }
    static int logged = 0;
    if (logged < 8) {
        logged++;
        char name[32] = {0};
        proc_selfname(name, sizeof(name));
        IOLog("KEBAB GOPDISP: client open %s rc=0x%x client=%p vptr=0x%llx\n", name, rc, c, vptr);
    }
}
void native_legacy_pm_observed(unsigned, IOReturn, unsigned long) {}
void native_legacy_frame_observed(unsigned kind, uint64_t count, uint64_t minx, uint64_t miny, uint64_t maxx, uint64_t maxy)
{
    uint32_t n = kind == 0 ? ++g_content_frames : ++g_blank_frames;
    if (n <= 8 || (n % 600) == 0) {
        IOLog("KEBAB GOPDISP: frame #%u kind=%u count=%llu bbox=%llu,%llu-%llu,%llu\n",
              n, kind, count, minx, miny, maxx, maxy);
    }
}
void native_legacy_frame_colors_observed(const uint32_t *, const uint64_t *, uint64_t) {}
void native_legacy_swap_validation_observed(bool accepted, unsigned reason, const void *, const void *)
{
    static unsigned n = 0;
    n++;
    if (!accepted) g_swap_rejects++;
    if (!accepted && (n == 1 || (n % 100) == 0)) {
        IOLog("KEBAB GOPDISP: swap rejected reason=%u count=%u\n", reason, n);
    }
}
void native_legacy_surface_rejected(uint64_t w, uint64_t h, uint32_t fmt, uint32_t planes, uint64_t stride, uint64_t alloc, uint64_t len)
{
    static unsigned n = 0;
    n++;
    g_surface_rejects++;
    if (n == 1 || (n % 100) == 0) {
        IOLog("KEBAB GOPDISP: surface rejected %llux%llu fmt=0x%x pl=%u str=%llu alloc=%llu len=%llu\n",
              w, h, fmt, planes, stride, alloc, len);
    }
}
bool native_legacy_prepare_scanout(void) { return true; }
void native_legacy_transfer_observed(IOReturn rc, const void *, uint64_t bytes)
{
    static unsigned n = 0;
    n++;
    g_swaps++;
    if (n <= 3 || (n % 120) == 0) IOLog("KEBAB GOPDISP: swap #%u rc=0x%x bytes=%llu\n", n, rc, bytes);
}
void native_legacy_copy_timing_observed(uint64_t, uint64_t) {}
void native_legacy_retirement_observed(IOService *)
{
    uint32_t n = ++g_retirements;
    if (n <= 3 || (n % 120) == 0) IOLog("KEBAB GOPDISP: retire #%u\n", n);
}
bool native_legacy_gpu_offer(void *, IOMemoryDescriptor *, uint64_t, uint32_t, uint32_t, uint32_t) { return false; }
void native_legacy_gpu_fallback_observed(int) {}
void native_legacy_vsync_observed(unsigned, unsigned) {}

// Optional macOS/IOAV hooks unused on iOS 16.
void native_legacy_swap_info_dispatch(void *, void *) {}
IOReturn native_legacy_relbufinfo_notify_dispatch(void *, uint32_t, uint64_t, uint64_t) { return kIOReturnUnsupported; }
OSObject *native_legacy_ioav_timing(const void *, uint32_t, uint32_t) { return nullptr; }
void native_legacy_ioav_timing_colors(OSObject *, OSArray *) {}
void native_legacy_hotplug_notify(void *, uint64_t) {}
OSObject *native_legacy_ioav_color(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t, uint32_t) { return nullptr; }

// GPU/DPU weak hooks: display-only candidate uses CPU GOP copy (no GPU handoff).
void native_adreno_arm_display_watch(uint32_t, uint32_t, uint32_t, bool) {}
void native_adreno_disarm_display_watch(void) {}
void native_adreno_register_display_wake(void (*)(void *), void *) {}
bool native_adreno_surface_fence(uint64_t, uint64_t, uint64_t, void *) { return false; }
uint32_t native_ufs_dpu_map(unsigned, const uint64_t *, unsigned) { return 0; }
volatile uint32_t native_ufs_dpu_state = 0;
}

static void kebab_gop_status_thread(void *, wait_result_t)
{
    for (int t = 10; t <= 240; t += 10) {
        IOSleep(10000);
        uint32_t sw = g_swaps, rt = g_retirements, cf = g_content_frames, bf = g_blank_frames;
        IOLog("KEBAB GOPDISP ST: t=%ds load=0x%x/0x%x/0x%x root=%u start=%u reg=%u clients=%u swaps=%u ret=%u content=%u blank=%u swrej=%u srej=%u c2=%llu/%llu/%llu/%llu/%llu/%llu/%llu/%llu\n",
              t, g_load_kr[0], g_load_kr[1], g_load_kr[2], g_surface_root_seen,
              g_display_started, g_registered, g_clients, sw, rt, cf, bf, g_swap_rejects, g_surface_rejects,
              native_legacy_c2_stats[0], native_legacy_c2_stats[1], native_legacy_c2_stats[2], native_legacy_c2_stats[3],
              native_legacy_c2_stats[4], native_legacy_c2_stats[5], native_legacy_c2_stats[6], native_legacy_c2_stats[7]);
    }
    thread_terminate(current_thread());
}

static void kebab_gop_start_thread(void *, wait_result_t)
{
    IOLog("KEBAB GOPDISP: start thread\n");
    {
        thread_t st = nullptr;
        if (kernel_thread_start(kebab_gop_status_thread, nullptr, &st) == KERN_SUCCESS) thread_deallocate(st);
    }
    /* Reference: perseus-ios16-port/package/PerseusGopDisplay.cpp:700-706.
     * Prelinked original display/Surface/GPU kexts must be started before we
     * instantiate NativeLegacyDisplay; their OSMetaClass globals (e.g.
     * IOMobileFramebufferLegacy::gMetaClass) are populated by kext start. */
    const char *ids[3] = { "com.apple.iokit.IOSurface", "com.apple.iokit.IOMobileGraphicsFamily", "com.apple.iokit.IOGPUFamily" };
    bool loaded[3] = { false, false, false };
    kern_return_t kr[3] = { kIOReturnNotReady, kIOReturnNotReady, kIOReturnNotReady };
    for (int attempt = 0; attempt < 100; ++attempt) {
        for (int i = 0; i < 3; ++i) {
            if (!loaded[i]) {
                kr[i] = OSKextLoadKextWithIdentifier(ids[i]);
                g_load_kr[i] = (uint32_t)kr[i];
                if (kr[i] == kOSReturnSuccess) loaded[i] = true;
            }
        }
        if (loaded[0] && loaded[1] && loaded[2]) break;
        IOSleep(100);
    }
    IOLog("KEBAB GOPDISP: load IOSurface=0x%x IOMobileGraphicsFamily=0x%x IOGPUFamily=0x%x\n", kr[0], kr[1], kr[2]);

    OSDictionary *matching = OSDictionary::withCapacity(1);
    OSString *name = OSString::withCString("IOCoreSurfaceRoot");
    if (matching && name) matching->setObject(gIONameMatchKey, name);
    OSSafeReleaseNULL(name);
    IOService *surfaceRoot = matching ? IOService::waitForMatchingService(matching, 10000000000ULL) : nullptr;
    IOLog("KEBAB GOPDISP: IOCoreSurfaceRoot=%p\n", surfaceRoot);
    if (surfaceRoot) g_surface_root_seen = 1;
    OSSafeReleaseNULL(surfaceRoot);
    OSSafeReleaseNULL(matching);

    void *handle = OSMetaClass::preModLoad(g_kernel_kmod_info.name);
    if (!handle) {
        IOLog("KEBAB GOPDISP: preModLoad failed\n");
    } else {
        native_legacy_display_static_init();
        kern_return_t mkr = OSMetaClass::postModLoad(handle);
        IOLog("KEBAB GOPDISP: postModLoad=0x%x\n", mkr);
    }

    PE_Video video = {};
    for (int i = 0; i < 500; ++i) {
        if (!PE_current_console(&video) && video.v_baseAddr && video.v_width && video.v_height &&
            video.v_depth == 32 && !video.v_rotate) break;
        IOSleep(10);
    }
    const uint64_t base = video.v_baseAddr & ~0xFULL;
    if (!base || !video.v_width || !video.v_height || video.v_rowBytes < (uint64_t)video.v_width * 4) {
        IOLog("KEBAB GOPDISP: no boot GOP video (base=0x%llx %ux%u stride=%u)\n",
              video.v_baseAddr, video.v_width, video.v_height, video.v_rowBytes);
        thread_terminate(current_thread());
        return;
    }
    IOLog("KEBAB GOPDISP: GOP base=0x%llx %ux%u stride=%u display=%u depth=%u rotate=%u\n",
          base, video.v_width, video.v_height, video.v_rowBytes, video.v_display, video.v_depth, video.v_rotate);

    IOService *parent = IOService::getResourceService();
    IOService *nub = new IOService;
    IODeviceMemory *mem = IODeviceMemory::withRange(base, (uint64_t)video.v_rowBytes * video.v_height);
    OSArray *ranges = OSArray::withCapacity(1);
    bool started = false;
    if (nub && mem && ranges && parent && nub->init()) {
        ranges->setObject(mem);
        nub->setDeviceMemory(ranges);
        nub->setName("NativeGOPFramebuffer");
        uint32_t dpi = 458;
        if (OSData *pitch = OSData::withBytes(&dpi, sizeof(dpi))) {
            nub->setProperty("dot-pitch", pitch);
            pitch->release();
        }
        if (nub->attach(parent) && nub->start(parent)) {
            if (IORegistryEntry *node = IORegistryEntry::fromPath("/arm-io/kebab-display", gIODTPlane)) {
                nub->attachToParent(node, gIODTPlane);
                node->release();
            }
            IOService *display = native_legacy_display_allocate();
            g_display_allocated = display != nullptr;
            IOLog("KEBAB GOPDISP: NativeLegacyDisplay alloc=%p\n", display);
            if (display && display->init()) {
                SInt32 score = 0;
                started = display->attach(nub) && display->probe(nub, &score) && display->start(nub);
                g_display_started = started;
                IOLog("KEBAB GOPDISP: NativeLegacyDisplay start %s (%ux%u @ 0x%llx)\n",
                      started ? "ok" : "failed", video.v_width, video.v_height, base);
            }
        }
    }
    OSSafeReleaseNULL(ranges);
    OSSafeReleaseNULL(mem);
    thread_terminate(current_thread());
}

extern "C" void start_kebab_gop_display(void)
{
    thread_t th = nullptr;
    if (kernel_thread_start(kebab_gop_start_thread, nullptr, &th) == KERN_SUCCESS) {
        thread_deallocate(th);
    }
}
