#!/usr/bin/env python3
"""Build the pipa/Adreno650 A650 GPU probe archive against the 16K kebab XNU recipes.

Reference sources: UniXNU-kebab-4k-v2 (kebab 4K port of pipa/Adreno650; 12-stage
GPU probe logs in kebabwork/v2-display39-c1.log) and UniXNU-pipa-macos27.
This script changes only build integration; the driver sources stay in
drivers/Adreno650, kits/, and package/gpu-pipa/.
"""
import json, os, re, subprocess, sys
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
archive = out / 'libAdreno740.a'
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'ar', 'rcs', str(archive), *map(str, objects)], check=True)
print(f'PASS: {len(objects)} A650/16K objects archived to {archive}')
