// SPDX-License-Identifier: MIT
#pragma once
// Exact original 20H392 IOAcceleratorES base, audited from the prelinked
// IOGPUFamily on 2026-12-30 (scripts/data/ioaccelerator-base-abi-20H392.json):
// 136-byte IOService subclass; vtable has 168 entries and differs from IOService
// only at [0,1,7] (destructors + getMetaClass); no operational overrides.
// This declares a real ancestry; no original class, method, vtable or metaclass
// is replaced. Constructor/destructor/metaclass addresses are bound in the
// staged accelerator build; see scripts/build-gpu-pipa-16k.py.
#include <IOKit/IOService.h>
class IOAcceleratorES : public IOService {
 OSDeclareAbstractStructors(IOAcceleratorES)
};
static_assert(sizeof(IOService)==136 && sizeof(IOAcceleratorES)==136,"Qualified original 20H392 accelerator base extent");
