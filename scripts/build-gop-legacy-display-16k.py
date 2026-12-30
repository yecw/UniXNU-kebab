#!/usr/bin/env python3
"""Build the 20H392 original IOMobileFramebufferLegacy + GOP display archive for kebab 16K.

Reference: perseus-ios16-port/scripts/build-perseus-pmgr.py (20H392 ABI, bindings,
deferred metaclass init) and UniXNU drivers/GopFramebuffer (NativeLegacyDisplay).
The original IOMobileGraphicsFamily/IOSurface kexts are prelinked from 20H392; this
archive only supplies the board bridge and the legacy display subclass bound to the
unchanged original class. Run by unixnu build kernel via board.toml archives.
"""
import json, os, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEVICE = Path(os.environ.get('UNIXNU_DEVICE') or ROOT)
OUT = ROOT / 'build/gop-legacy-display'
OUT.mkdir(parents=True, exist_ok=True)
MACHINE = os.environ.get('XNU_MACHINE_CONFIG') or 'BCM2837'
SLIDE = -0x1effcdc8000  # p33 emit_prelink slide
LEGACY_VPTR = 0xfffffff006def8e0

# 20H392 original IOMobileFramebufferLegacy ABI (338 slots, 0x1660 bytes).
#   request: surfaces=+2184, next=+2408, prev=+2416
PURE_20H392 = {211, 212, 242, 243, 292, 293, 321, 322, 329}

abi_hdr = '''// SPDX-License-Identifier: BSD-2-Clause-Patent
// Generated ABI header for Apple iOS 16.7.16 (20H392) IOMobileFramebufferLegacy (338 slots, 0x1660 bytes)
#pragma once
#include <IOKit/IOService.h>
#include <libkern/libkern.h>
struct OriginalLegacySwapRequest;
struct OriginalLegacyStateRequest {uint32_t skipRequested,requested,skipPowered,powered;uint8_t changed;uint8_t pad[11];};
static constexpr unsigned kLegacyVsyncClients=4992;
static constexpr unsigned kRequestRect0=17,kRequestRect1=81,kRequestMasks=792,kRequestOptions=804,kRequestDims=816,kRequestSurfaces=2184;
#define NATIVE_LEGACY_LEAVES(LEAF) LEAF(211) LEAF(242) LEAF(243) LEAF(292) LEAF(293) LEAF(322) LEAF(329)
class IOMobileFramebufferLegacy : public IOService {
 OSDeclareAbstractStructors(IOMobileFramebufferLegacy)
 unsigned char originalPrivate[0x1660-sizeof(IOService)];
public:
 void installBootDimensions(uint32_t width,uint32_t height) {
  *reinterpret_cast<uint32_t *>(reinterpret_cast<unsigned char *>(this)+5208)=width;
  *reinterpret_cast<uint32_t *>(reinterpret_cast<unsigned char *>(this)+5212)=height;
 }
 const OriginalLegacySwapRequest *pendingSwapRequest() const {
  const OriginalLegacySwapRequest *request=nullptr;
  memcpy(&request,reinterpret_cast<const unsigned char *>(this)+4880,sizeof(request));return request;
 }
 const OriginalLegacySwapRequest *queuedAfter(const OriginalLegacySwapRequest *request) const {
  const OriginalLegacySwapRequest *next=nullptr;
  if(request)memcpy(&next,reinterpret_cast<const unsigned char *>(request)+2408,sizeof(next));
  return next;
 }
 bool activateOnlyPendingSwap(const OriginalLegacySwapRequest *request) {
  auto self=reinterpret_cast<unsigned char *>(this);
  auto bytes=reinterpret_cast<const unsigned char *>(request);
  const void *current=nullptr,*head=nullptr,*tail=nullptr,*next=nullptr,*previous=nullptr;
  memcpy(&current,self+4872,8);memcpy(&head,self+4880,8);memcpy(&tail,self+4888,8);
  if(!request || current || head!=request)return false;
  memcpy(&next,bytes+2408,8);memcpy(&previous,bytes+2416,8);
  if(previous!=self+4880)return false;
  if(next) {
   const void *link=self+4880;
   memcpy(const_cast<unsigned char *>(reinterpret_cast<const unsigned char *>(next))+2416,&link,8);
  } else if(tail!=bytes+2408)return false;
  memcpy(self+4872,&request,8);
  if(next) {memcpy(self+4880,&next,8);}
  else {const void *empty=nullptr,*emptyTail=self+4880;memcpy(self+4880,&empty,8);memcpy(self+4888,&emptyTail,8);}
  return true;
 }
 void free() override;
 bool init(OSDictionary *properties=nullptr) override;
 IOReturn setProperties(OSObject *) override;
 void systemWillShutdown(IOOptionBits) override;
 IOService *probe(IOService *,SInt32 *) override;
 bool start(IOService *) override;
 void stop(IOService *) override;
 IOWorkLoop *getWorkLoop() const override;
 IOReturn newUserClient(task_t,void *,UInt32,IOUserClient **) override;
 IOReturn setPowerState(unsigned long,IOService *) override;
'''
for i in range(168, 338):
    if i == 184: abi_hdr += ' virtual bool isMainDisplay();\n'
    elif i == 188: abi_hdr += ' virtual IOReturn getDotPitch(uint32_t *);\n'
    # 20H392 selector 0x4a dispatch (IOMobileGraphicsFamily 0x5bfec14) passes
    # exactly index (w1), count (x2), key (x3); it does not set x4, so the
    # 4-argument (…, uint32_t *mask) form from newer ABIs would read the
    # caller's target/client pointer as mask and corrupt the user client.
    elif i == 212: abi_hdr += ' virtual IOReturn supportedFrameInfo(uint32_t,uint32_t *,char *)=0;\n'
    elif i == 246: abi_hdr += ' virtual void getDisplayDimensions(uint32_t *,uint32_t *);\n'
    elif i == 274: abi_hdr += ' virtual bool startHardware();\n'
    elif i == 276: abi_hdr += ' virtual void kickSwapQueue();\n'
    elif i == 281: abi_hdr += ' virtual void completeCurrentSwap();\n'
    elif i == 282: abi_hdr += ' virtual bool validateSwap(const OriginalLegacySwapRequest *);\n'
    elif i == 287: abi_hdr += ' virtual bool getRefreshAttributes(uint64_t *,bool);\n'
    elif i == 321: abi_hdr += ' virtual IOReturn collectCompletionReports(uint32_t,void *,uint32_t *,uint32_t)=0;\n'
    elif i == 336: abi_hdr += ' virtual int applyStateRequest(OriginalLegacyStateRequest *,bool);\n'
    elif i in PURE_20H392: abi_hdr += f' virtual __attribute__((noreturn)) void opaque{i}()=0;\n'
    else: abi_hdr += f' virtual void opaque{i}();\n'
abi_hdr += '};\nstatic_assert(sizeof(IOMobileFramebufferLegacy)==0x1660,"20H392 IOMobileFramebufferLegacy size");\n'
(OUT / 'OriginalLegacyFramebufferABI.h').write_text(abi_hdr)

gop_dir = next((p for p in (ROOT/'drivers/GopFramebuffer', DEVICE/'drivers/GopFramebuffer') if p.is_dir()), DEVICE/'drivers/GopFramebuffer')
bridge = next((p for p in (ROOT/'package/KebabGopDisplay.cpp', DEVICE/'package/KebabGopDisplay.cpp') if p.is_file()), DEVICE/'package/KebabGopDisplay.cpp')
cxx_recipe = json.loads((ROOT/f'build/xnu/ios-obj/DEVELOPMENT_ARM64_{MACHINE}/iokit/DEVELOPMENT/IOPlatformExpert.cpo.json').read_text().strip().rstrip(','))

def compile_cpp(source: Path, obj: Path, extra=()):
    cmd=[]; i=0; args=cxx_recipe['arguments']
    while i < len(args):
        a=args[i]
        if a == cxx_recipe['file']: cmd.append(str(source))
        elif a == '-o': cmd += ['-o', str(obj)]; i += 1
        elif a == '-MJ': i += 1
        elif a == '-Xclang' and i + 1 < len(args) and args[i+1].startswith('-W'): i += 1
        elif not a.startswith('-W'): cmd.append(a)
        i += 1
    cmd += ['-I', str(OUT), '-I', str(gop_dir), '-I', str(ROOT/'.cache/xnu-work/osfmk'),
            '-I', str(ROOT/'.cache/xnu-work/iokit'), '-Wno-everything', '-fno-stack-check']
    cmd += list(extra)
    subprocess.check_call(cmd, cwd=cxx_recipe['directory'])
    return obj

def defer_macho_init(src_o: Path, dst_o: Path, sym_name: str):
    data = bytearray(src_o.read_bytes())
    magic, _, _, _, ncmds, _, _, _ = struct.unpack_from('<8I', data, 0)
    assert magic == 0xfeedfacf
    off = 32; found_sec = False; found_sym = False
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<2I', data, off)
        if cmd == 0x19:
            nsects = struct.unpack_from('<I', data, off + 64)[0]
            soff = off + 72
            for _ in range(nsects):
                sectname = data[soff:soff+16].split(b'\0', 1)[0]
                if sectname == b'__mod_init_func':
                    data[soff:soff+16] = b'__mod_init_skip\0'
                    flags = struct.unpack_from('<I', data, soff + 64)[0]
                    struct.pack_into('<I', data, soff + 64, flags & ~0xff)
                    found_sec = True
                soff += 80
        elif cmd == 0x02:
            symoff, nsyms, stroff, _ = struct.unpack_from('<4I', data, off + 8)
            target = sym_name.encode() + b'\0'
            for s in range(nsyms):
                eoff = symoff + s * 16
                strx, n_type, n_sect, n_desc, n_val = struct.unpack_from('<IBBHQ', data, eoff)
                end = data.find(b'\0', stroff + strx)
                if bytes(data[stroff + strx:end + 1]) == target:
                    data[eoff + 4] = n_type | 0x01
                    found_sym = True
        off += cmdsize
    assert found_sec and found_sym, f'defer init failed for {src_o}'
    dst_o.write_bytes(data)

nld_o = OUT / 'NativeLegacyDisplay.o'
nld_late_o = OUT / 'NativeLegacyDisplay.late.o'
bridge_o = OUT / 'KebabGopDisplay.o'
bind_o = OUT / 'original-bindings.o'
nld = gop_dir / 'NativeLegacyDisplay.cpp'
compile_cpp(nld, nld_o, ('-DPE_parse_boot_argn=kebab_parse_boot_argn',))
compile_cpp(bridge, bridge_o)
defer_macho_init(nld_o, nld_late_o, '__GLOBAL__sub_I_NativeLegacyDisplay.cpp')

sys.path.insert(0, str(ROOT/'kits/XnuPrelink'))
try:
    from native_prelink import macho, backed_offset
except Exception:
    sys.path.insert(0, str(ROOT/'kits/NativePrelink'))
    from native_prelink import macho, backed_offset

kc_path = Path(os.environ['UNIXNU_KERNELCACHE'])
kc = kc_path.read_bytes(); kc_info = macho(kc)
voff = backed_offset(kc_info['segments'], LEGACY_VPTR, 338 * 8, len(kc))
legacy_slots = struct.unpack_from('<338Q', kc, voff)

raw = nld_o.read_bytes(); nld_info = macho(raw)
st = next(p for c, p, _ in nld_info['commands'] if c == 2)
sy, count, str_off, _ = struct.unpack_from('<4I', raw, st + 8)
symbols = []
for idx in range(count):
    ix, kind, section, _, va = struct.unpack_from('<IBBHQ', raw, sy + idx * 16)
    symbols.append((raw[str_off + ix:raw.index(b'\0', str_off + ix)].decode(), va, kind))
vtable_va = next(va for name, va, _ in symbols if name == '__ZTV19NativeLegacyDisplay')
relocs = {}
for seg in nld_info['segments']:
    for sec in seg['sections']:
        if sec['va'] <= vtable_va < sec['va'] + sec['size']:
            ro, rc = struct.unpack_from('<2I', raw, sec['command_offset'] + 56)
            for r in range(rc):
                offset, bits = struct.unpack_from('<2I', raw, ro + r * 8)
                if (bits >> 27) & 1 and (bits >> 28) == 0 and ((bits >> 25) & 3) == 3:
                    relocs[sec['va'] + offset] = symbols[bits & 0xffffff][0]

bindings = {
    '__ZN25IOMobileFramebufferLegacyC2EPK11OSMetaClass': 0xfffffff005c0bbbc + SLIDE,
    '__ZN25IOMobileFramebufferLegacyD2Ev': 0xfffffff005c0bc08 + SLIDE,
    '__ZN25IOMobileFramebufferLegacy10gMetaClassE': 0xfffffff007a45540 + SLIDE,
    '__ZTV25IOMobileFramebufferLegacy': (LEGACY_VPTR - 16) + SLIDE,
    '_native_legacy_vsync_notify': 0xfffffff005c1b838 + SLIDE,
    '_native_legacy_set_refresh_properties': 0xfffffff005c23610 + SLIDE,
    '_native_legacy_surface_descriptor': 0xfffffff005a4e724 + SLIDE,
    '_native_legacy_surface_width': 0xfffffff005a4e7f4 + SLIDE,
    '_native_legacy_surface_height': 0xfffffff005a4e7fc + SLIDE,
    '_native_legacy_surface_stride': 0xfffffff005a4e80c + SLIDE,
    '_native_legacy_surface_format': 0xfffffff005a4e7e4 + SLIDE,
    '_native_legacy_surface_allocation': 0xfffffff005a4e834 + SLIDE,
    '_native_legacy_surface_planes': 0xfffffff005a4e82c + SLIDE,
}
for slot in range(338):
    sym = relocs.get(vtable_va + 16 + slot * 8)
    assert sym, f'missing vtable relocation at slot {slot}'
    if '25IOMobileFramebufferLegacy' in sym:
        bindings[sym] = legacy_slots[slot] + SLIDE
direct_slot_map = {
    '__ZN25IOMobileFramebufferLegacy4freeEv': 14,
    '__ZN25IOMobileFramebufferLegacy4initEP12OSDictionary': 21,
    '__ZN25IOMobileFramebufferLegacy13setPropertiesEP8OSObject': 44,
    '__ZN25IOMobileFramebufferLegacy18systemWillShutdownEj': 79,
    '__ZN25IOMobileFramebufferLegacy5probeEP9IOServicePi': 85,
    '__ZN25IOMobileFramebufferLegacy5startEP9IOService': 86,
    '__ZN25IOMobileFramebufferLegacy4stopEP9IOService': 87,
    '__ZNK25IOMobileFramebufferLegacy11getWorkLoopEv': 111,
    '__ZN25IOMobileFramebufferLegacy13newUserClientEP4taskPvjPP12IOUserClient': 141,
    '__ZN25IOMobileFramebufferLegacy13setPowerStateEmP9IOService': 155,
    '__ZN25IOMobileFramebufferLegacy13isMainDisplayEv': 184,
    '__ZN25IOMobileFramebufferLegacy11getDotPitchEPj': 188,
    '__ZN25IOMobileFramebufferLegacy20getDisplayDimensionsEPjS0_': 246,
    '__ZN25IOMobileFramebufferLegacy13startHardwareEv': 274,
    '__ZN25IOMobileFramebufferLegacy13kickSwapQueueEv': 276,
    '__ZN25IOMobileFramebufferLegacy19completeCurrentSwapEv': 281,
    '__ZN25IOMobileFramebufferLegacy12validateSwapEPK25OriginalLegacySwapRequest': 282,
    '__ZN25IOMobileFramebufferLegacy20getRefreshAttributesEPyb': 287,
    '__ZN25IOMobileFramebufferLegacy17applyStateRequestEP26OriginalLegacyStateRequestb': 336,
}
for sym, _, kind in symbols:
    if kind == 1 and '25IOMobileFramebufferLegacy' in sym and sym not in bindings:
        assert sym in direct_slot_map, f'unmapped IOMobileFramebufferLegacy symbol: {sym}'
        bindings[sym] = legacy_slots[direct_slot_map[sym]] + SLIDE

(OUT/'original-bindings.S').write_text(''.join(f'.globl {name}\n.set {name}, {va:#x}\n' for name, va in sorted(bindings.items())))
clang = cxx_recipe['arguments'][0]
subprocess.check_call([clang, '--target=arm64-apple-ios16.7.0', '-c', str(OUT/'original-bindings.S'), '-o', str(bind_o)], cwd=cxx_recipe['directory'])

archive = OUT / 'libKebabLegacyDisplay.a'
archive.unlink(missing_ok=True)
subprocess.check_call(['xcrun', 'ar', 'rcs', str(archive), str(nld_late_o), str(bridge_o), str(bind_o)])
print(f'PASS: built {archive} ({len(bindings)} bindings, 20H392 Legacy 338 slots)')
