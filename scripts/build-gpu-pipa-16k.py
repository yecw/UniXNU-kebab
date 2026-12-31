#!/usr/bin/env python3
"""Build the pipa/Adreno650 A650 GPU probe archive against the 16K kebab XNU recipes.

Reference sources: UniXNU-kebab-4k-v2 (kebab 4K port of pipa/Adreno650; 12-stage
GPU probe logs in kebabwork/v2-display39-c1.log) and UniXNU-pipa-macos27.
This script changes only build integration; the driver sources stay in
drivers/Adreno650, kits/, and package/gpu-pipa/.
"""
import hashlib, json, os, re, shutil, struct, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEVICE = Path(os.environ.get('UNIXNU_DEVICE') or str(ROOT))
OBJ = ROOT / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837'
c_recipe = json.loads((OBJ / 'bsd/DEVELOPMENT/bsd_init.o.json').read_text().strip().rstrip(','))
cxx_recipe = json.loads((OBJ / 'iokit/DEVELOPMENT/IOPlatformExpert.cpo.json').read_text().strip().rstrip(','))
out = ROOT / 'build/adreno740'
out.mkdir(parents=True, exist_ok=True)

driver = next((p for p in (ROOT / 'drivers/Adreno650', DEVICE / 'drivers/Adreno650') if p.is_dir()),
              DEVICE / 'drivers/Adreno650')
kits = next((p for p in (ROOT / 'kits', DEVICE / 'kits') if (p / 'ArmSmmu4K').is_dir()), DEVICE / 'kits')
pkg = next((p for p in (ROOT / 'kits/kebab/gpu-pipa', ROOT / 'package/gpu-pipa', DEVICE / 'package/gpu-pipa')
            if p.is_dir()), DEVICE / 'package/gpu-pipa')
sources = sorted((kits / 'ArmSmmu4K').glob('ArmSmmu4K*.c')) + [kits / 'AdrenoPM4' / 'AdrenoPM4.c']
sources += [kits / 'AdrenoFirmware' / (name + '.c') for name in
            ('AdrenoFirmware', 'AdrenoHfi', 'AdrenoHfiStartup', 'AdrenoHfiVotes')]
sources += [pkg / 'pipa' / 'A650Gmu.c']
sources += [driver / (name + '.cpp') for name in (
    'NativeAdrenoGpuContext', 'NativeAdrenoSmmuContext', 'NativeAdrenoSmmuMemory',
    'NativeAdrenoMemory', 'NativeAdrenoCpu', 'NativeAdrenoVm', 'NativeAdrenoRing',
    'NativeAdrenoSubmit', 'NativeAdrenoTimer', 'NativeAdrenoUserClient',
    'NativeAdrenoPublish', 'NativeAdrenoCpInit', 'NativeAdrenoIrq',
    'NativeAdrenoGmuContext', 'NativeAdrenoGmuMemory', 'NativeAdrenoPreempt')]
sources += [pkg / 'GpuProbe.cpp', pkg / 'GpuFirmwareA650.c', pkg / 'gpu-port-support.cpp']

def compile_one(source):
    recipe = c_recipe if source.suffix == '.c' else cxx_recipe
    args = recipe['arguments']
    obj = out / (source.stem + ('.kit.o' if source.suffix == '.c' else '.o'))
    cmd, i = [], 0
    while i < len(args):
        value = args[i]
        if value == recipe['file']:
            cmd.append(str(source))
        elif value == '-o':
            cmd += ['-o', str(obj)]
            i += 1
        elif value in ('-MF', '-MJ'):
            i += 1
        elif value == '-Xclang' and i + 1 < len(args) and args[i + 1].startswith('-W'):
            i += 1
        elif not value.startswith('-W') and value not in ('-MD', '-MP'):
            cmd.append(value)
        i += 1
    cmd += ['-I', str(kits / 'AdrenoPM4'), '-I', str(kits / 'ArmSmmu4K'), '-I', str(kits / 'AdrenoFirmware'),
            '-I', str(pkg), '-I', str(pkg / 'pipa'), '-I', str(driver),
            '-I', str(ROOT / '.cache/xnu-work/osfmk'),
            # The XNU recipe has no stack-probe runtime; one Adreno650 frame would otherwise call ___chkstk_darwin.
            '-fno-stack-check']
    if source.name == 'GpuProbe.cpp':
        cmd.append('-DPIPA_GPU_ACCELERATOR=0')
    result = subprocess.run(cmd, cwd=recipe['directory'], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f'{source}:\n' + result.stderr[-4000:])
    return obj

objects = [compile_one(s) for s in sources]

# Staged AGXAccelerator (drivers/Adreno650/NativeAdrenoAccelerator.cpp): its
# static initializer must run only after original IOGPUFamily is loaded, so it
# is compiled and bound against the audited 20H392 IOAcceleratorES ABI
# (scripts/data/ioaccelerator-base-abi-20H392.json), removed from __mod_init_func
# and added as a late object. The board bridge calls the exported initializer
# and constructs an unpublished probe object; no service is published here.
def build_staged_accelerator():
    abi_path = ROOT / 'scripts/data/ioaccelerator-base-abi-20H392.json'
    source = driver / 'NativeAdrenoAccelerator.cpp'
    if not abi_path.exists() or not source.exists():
        print('accelerator: ABI/source absent; staged object skipped')
        return []
    plan = json.loads(abi_path.read_text())
    if plan.get('instance_bytes') != 136 or plan.get('virtual_entries') != 168 or plan.get('operational_overrides'):
        sys.exit('accelerator: audited IOAcceleratorES ABI is not the expected 136-byte/168-entry base')
    obj = compile_one(source)
    sys.path.insert(0, str(ROOT / 'kits/XnuPrelink'))
    from native_prelink import macho
    raw = obj.read_bytes()
    im = macho(raw)
    st = next(p for c, p, _ in im['commands'] if c == 2)
    at, count, strings, _ = struct.unpack_from('<4I', raw, st + 8)
    symbols = []
    for k in range(count):
        ix, kind, section, _, va = struct.unpack_from('<IBBHQ', raw, at + k * 16)
        symbols.append((raw[strings + ix:raw.index(b'\0', strings + ix)].decode(), va, kind))
    mangled = f'{len("IOAcceleratorES")}IOAcceleratorES'
    bindings = {
        f'__ZN{mangled}C2EPK11OSMetaClass': int(plan['protected_compatible_constructor_aliases'][0], 16),
        f'__ZN{mangled}D2Ev': int(plan['nondeleting_destructor'], 16),
        f'__ZN{mangled}10gMetaClassE': int(plan['metaclass'], 16),
    }
    undefined = {n for n, _, k in symbols if k == 1 and mangled in n}
    extra = undefined - set(bindings)
    if extra or not undefined & set(bindings):
        sys.exit('accelerator: unexpected original-base imports: %s' % sorted(extra))
    asm = out / 'original-bindings.S'
    asm.write_text(''.join(f'.globl {n}\n.set {n}, {a:#x}\n' for n, a in sorted(bindings.items()) if n in undefined))
    target = next((a.split('=', 1)[1] for a in cxx_recipe['arguments'] if a.startswith('--target=')), 'arm64-apple-ios16.7')
    bindings_obj = out / 'original-bindings.o'
    subprocess.run(['xcrun', 'clang', '-target', target, '-c', str(asm), '-o', str(bindings_obj)], check=True)
    objcopy = shutil.which('llvm-objcopy') or '/opt/homebrew/opt/llvm/bin/llvm-objcopy'
    late = out / 'NativeAdrenoAccelerator.late.o'
    subprocess.run([objcopy, '--remove-section=__DATA,__mod_init_func',
                    '--globalize-symbol=__GLOBAL__sub_I_NativeAdrenoAccelerator.cpp', str(obj), str(late)], check=True)
    (out / 'accelerator-build-report.json').write_text(json.dumps(dict(
        abi_sha256=hashlib.sha256(abi_path.read_bytes()).hexdigest(),
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        bindings={n: hex(a) for n, a in bindings.items()},
        late_object_sha256=hashlib.sha256(late.read_bytes()).hexdigest(),
        original_instructions_modified=False, runtime_qualified=False,
    ), indent=2) + '\n')
    print(f'accelerator: staged AGXAccelerator bound to 20H392 IOAcceleratorES ({len(undefined)} imports)')
    return [late, bindings_obj]

objects += build_staged_accelerator()
archive = out / 'libAdreno740.a'
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'ar', 'rcs', str(archive), *map(str, objects)], check=True)
print(f'PASS: {len(objects)} A650/16K objects archived to {archive}')
