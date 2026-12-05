# GFander 线（iOS 16.7.16 / XNU 8796 / 16 KiB）缺失文件盘点与补齐计划

- 版本：2026-12-01 02:40（只读盘点；未构建、未刷机、未改代码）
- 对象：`/Users/luminzhi/UniXNU/GFander-kebab`（HEAD `afd09c5`，未提交改动含
  `scripts/build-xnu-16k-kebab.sh`、`scripts/xnu-16k-compat/`）
- 已完成（本文件不重复）：16K 内核编出（`build/xnu/kernel.macho`，463+5 补丁、`XNU_NATIVE_PAN=1`）；
  `prelink-16k.bin`（62,234,624 B，供体 sha256 `2ec297ba…` 与
  `docs/BUILD-BASELINE-20261029.md:31-33` 一致，slide `-0x1effcdc8000`）；
  `unixnu payload` 产出 64 MiB FAT（`kebabwork/out16/kebab/payload/payload.img`）。

---

## 0. 结论摘要

1. **"GFander 验证过的打包链"里 4 个脚本在本工作区、三个 kebab 仓库副本、GitHub 公开仓库里
   都不存在**（`strip_ctf.py`、`check_loader.py`、`pack-payload.py`、`pack-boot.py`），
   它们只存在于 GFander 的三台个人机器上（`package-build.py` 里是绝对路径 `D:/LOS/HiOS/...`）。
2. **其中 2 个可以判定"不需要"或"已被官方实现取代"**：我们编出的 16K 内核**没有 `__CTF` 段**
   （`llvm-objdump -h build/xnu/kernel.macho` 无 CTF），所以 `strip_ctf.py` 对本构建无作用；
   payload 打包用官方 `scripts/unixnu/payload.py`（FAT/`KEBABESP`）已经跑通，替代 `pack-payload.py`。
3. **真正缺、且必须补的只有两件**：
   (a) **loader 校验**（`check_loader.py` 的判据）：我们的 `emit_prelink.py` 不做段数/跨度/对齐/入口检查，
   但 `prelink-16k.bin` 实测**已通过**全部判据（18 段、跨度 `0x4e23000`、低 25 位 `0x4000`、入口在
   `__TEXT_EXEC`）——缺的是"每次构建都验一遍"的脚本；
   (b) **`driver-standardization/abi/{KebabPrelinkBindings.cpp,IOBlockStorageDevice.h}`**：
   这两个文件的内容其实**就在 `patches/xnu-8796-kebab/0173-z-kebab-prelink-storage-inputs.patch`
   里**（含 10 条 `.set` 固定绑定），只是没有落到 `driver-standardization/abi/` 目录。
4. **GFander 的 26 KB DarwinBoot 是 1024 字节 CommandLine 布局（`memSizeActual@0x478`），
   不是 8796 的 608 布局**（反汇编实证）；我们自己的 97 KB DarwinBoot 才同时写 8796 的
   `bootFlags@0x2d0` / `memSizeActual@0x2d8`。**16K 线不能用那个 26 KB loader**，
   除非按我们的源码重建——这条推翻了"26 KB loader 已按 8796 写"的前提。
5. GFander 的 96 MiB 方案（3 MiB FV + `XNUPAY01` payload@0x800000）与我们当前
   74 MiB 方案（70 MiB FV + FAT payload@FD+0x300000）**是两套不兼容的打包格式**，
   中间还隔着 Mu-Silicium-gfander 的 35 MiB FV 变体。选择哪套决定了后面要补什么。

---

## 1. 现状与卡点

| 环节 | 状态 | 证据 |
|---|---|---|
| 16K 内核 | ✅ 编出 | `GFander-kebab/logs/build-16k-2.log` 末行 `kernel: build/xnu/kernel.macho` |
| prelink | ✅ 产出 | `kebabwork/prelink-16k.bin`（62,234,624 B）、`kebabwork/prelink-16k.json`（6.8 MB） |
| payload（FAT） | ✅ 产出 | `kebabwork/out16/kebab/payload/payload.img`（64 MiB），ADT 用 `scripts/make-kebab-adt.py` |
| boot 镜像打包 | ⚠️ 手工/外部脚本 | GFander `board.toml` 是 format 1（无 `schema_version`）、**没有 `[bootimg.image]`**（`grep -c bootimg board.toml` = 0）；`scripts/` 无 `pack-bootimg.sh`/`pack-boot.py` |
| GFander 验证链 | ❌ 缺 4 个脚本 | `scripts/driver-standardization/package-build.py:24-60` |
| 存储 ABI 输入 | ⚠️ 缺落盘副本 | 同文件 `:34-37` 引用 `driver-standardization/abi/*`，目录不存在 |
| userdata/root | ❌ 设备上是 17.x 布局 | 20H392 APFS 布局只存在于 GFander 文档（`docs/STORAGE-PLAN.md:44-60`） |

**卡点定位**：`pack-bootimg.sh` 属于 **`UniXNU-kebab-stevedang`**（17.x 设备仓库），不在
GFander-kebab；它要求 `FD_SIZE <= 0x300000` 才接受第 4 个 payload 参数
（`UniXNU-kebab-stevedang/scripts/pack-bootimg.sh:38-49`），我们现在的 70 MiB FV 只能"先 dd 进 FD
再打包"。GFander 的 `repack-firmware.py` 走的是另一套（3 MiB FV + payload@0x800000，
`scripts/repack-firmware.py:1-20,50-70`）。

---

## 2. 缺失文件清单

"状态"列：**缺**＝工作区/三个 kebab 仓库副本/公开仓库都没有；**可提取**＝内容已存在于补丁或构建树；
**替代**＝有官方或参考实现可覆盖；**不需要**＝本构建不触发。

### 2.1 打包链（`package-build.py` 引用）

| 文件 | 引用位置 | 状态 | 同源/替代 | 补齐途径 | 自研？ |
|---|---|---|---|---|---|
| `scripts/p1-run/strip_ctf.py` | `package-build.py:24` | **不需要** | 本构建内核无 `__CTF`（`llvm-objdump -h build/xnu/kernel.macho` 无该段） | 在构建脚本里加一条断言（"内核不得含 `__CTF`"）；若将来开启 CTF，用 `llvm-objcopy --remove-section=__CTF` 等价 | 否（断言） |
| `scripts/p1-run/check_loader.py` | `package-build.py:33` | **缺** | 判据在 `docs/HANDOFF-2026-10-29.md:123`（段数≤64、跨度≤`0x0fe00000`、最低段低 25 位 `0x4000`、入口在 `__TEXT_EXEC`） | 写 30 行只读校验器，按上述判据读 Mach-O；`prelink-16k.bin` 实测全部通过（见 §3.4） | 判据已记录，脚本按判据重写 = **自研**（需批准） |
| `scripts/pack-payload.py` | `package-build.py:50` | **替代** | 官方 `UniXNU/scripts/unixnu/payload.py`（FAT `KEBABESP`，我们已跑通） | 继续用 `unixnu payload`；仅在要走 GFander `XNUPAY01` 格式时才需要重写（见 §2.3） | 否 |
| `scripts/pack-boot.py` | `package-build.py:59` | **替代/缺** | 两种：① 17.x 方案 = `UniXNU-kebab-stevedang/scripts/pack-bootimg.sh`＋payload dd 进 FD；② GFander 方案 = `repack-firmware.py`（需要 `signed.img` 模板） | 选定方案后二选一；① 不需要新文件 | 否 |
| `scripts/signed.img` | `package-build.py:59`、`docs/FIRMWARE.md:88-108` | **缺**（可由产物重建） | `kebabwork/unixnu-kebab-gfander-16k-container*.img`（96 MiB，`kernel_size=0x300070`，payload@0x800000=`XNUPAY01`）可作模板 | 用任一 96 MiB 同布局镜像改名 `signed.img`；**前提**：模板里的 FV 必须是 3 MiB（见 §4） | 否（复用产物） |
| `scripts/p1-run/prelink-fix/refresh_owner_manifest.py` | `package-build.py:57` | **路径不同** | 实际在 `scripts/refresh_owner_manifest.py` | 加符号链接或改 `package-build.py` 的路径（后者等于改参考脚本，不推荐） | 否 |
| `scripts/p1-run/prelink-fix/verify-0187-install.py` | `package-build.py:60` | **路径不同** | 实际在 `scripts/verify-0187-install.py` | 同上 | 否 |

> 说明：`package-build.py` 里 `r = Path('D:/LOS/HiOS/p1-run/prelink-fix')`、`h = r.parent.parent`
> 是 GFander Windows 工作机的绝对路径。要在本机跑，必须重写路径或按上面的"替代"走。

### 2.2 `driver-standardization/abi/`（`audit-storage-abi.py` 引用）

| 文件 | 引用 | 状态 | 说明 |
|---|---|---|---|
| `KebabPrelinkBindings.cpp` | `package-build.py:35`、`audit-storage-abi.py:17,38-45` | **可提取** | 内容在 `patches/xnu-8796-kebab/0173-z-kebab-prelink-storage-inputs.patch:52-72`（新文件，含 10 条 `.set`：`gMetaClass`、`doSetPriority`、`setProperties`、`get/setWriteCacheState`、`doGetProvisionStatus`、`C2`、`D2`、`getProperty`、`__ZTV`）；构建树 `.cache/xnu-work/iokit/Kernel/arm/KebabPrelinkBindings.cpp`（1965 B）即其落地副本 |
| `IOBlockStorageDevice.h` | `package-build.py:36`、`audit-storage-abi.py:18` | **可提取** | 同一补丁 `:1-20` 修改的 20H392 ABI 头；构建树 `.cache/xnu-work/iokit/IOKit/storage/IOBlockStorageDevice.h`（18,747 B）是打好补丁的实际内容 |
| `abi/storage-<ver>.json` | `package-build.py:37` | 产物 | 由 `audit-storage-abi.py` 生成（10 绑定 + 22 槽 vtable） |

补齐方式：从构建树（或对 8796 pristine 树应用 `0173-z` 后的文件）**原样复制**这两个文件到
`scripts/driver-standardization/abi/`。**不是自研**，属"参考实现里已经有、只是没落盘"。

### 2.3 固件 / loader

| 文件/单元 | 状态 | 证据 | 补齐途径 |
|---|---|---|---|
| DarwinBoot 26 KB（GFander 版）**源码** | **缺**（只有二进制） | `kebab-UEFI/src/Platforms/OnePlus/kebabPkg/UniXNU/DarwinBoot.efi`（26,112 B）、`Mu-Silicium-gfander/Platforms/OnePlus/kebabPkg/UniXNU/DarwinBoot.efi`（同尺寸）；`kebab-UEFI/patches/9999-worktree.patch:317-321` 以 `SECTION PE32` 直接嵌入预编译 | ① 用我们自己的 DarwinBoot 源码（`UniXNU/drivers/DarwinBoot`，97 KB，已含 8796 修正）；② 或在公开 fork 找源码（见 §2.5 检索结论） |
| `XNUPAY01` payload 格式解析 | **仅在 26 KB 二进制里** | 96 MiB 镜像 payload@0x800000 头 = `XNUPAY01`，字段：`+8` version=1、`+32/40` kernel 长度/对齐、`+48` ramdisk 长度、`+56` 32 字节哈希；我们 `UniXNU/drivers/DarwinBoot` **不认这个 magic**（grep 无 `XNUPAY`） | 只有拿到 GFander 的 loader 源码才能 1:1 重写；否则放弃此格式，改用 FAT payload |
| `XnuPayloadBlockIoDxe`（预编译 `XNUPAY.EFI`） | **缺源码** | `Mu-Silicium-gfander/Platforms/OnePlus/kebabPkg/kebab.dsc:97-98`："XnuPayloadBlockIoDxe is not in the published tree; the prebuilt XNUPAY.EFI is already inside XnuConfigFat12.img" | 仅 GFander `XNUPAY01` 方案需要；用 FAT 方案则不需要 |
| `UniXNU.efi` / `UniXNUDxe.efi` | 预编译（14 KB / 94 KB） | 同上目录 | 来自 UniXNU 上游构建；我们已有（`Mu-Silicium` 同款） |
| 20H392 APFS 输入（OS/SystemOS/AppOS 容器） | **缺** | 见 §5；`ipsw/iPhone10,3,iPhone10,6_16.7.16_20H392_Restore.ipsw`（6.17 GB）在，但 `*apfs-inputs*` 目录与 20H392 userdata 镜像都不在磁盘上 | 用仓库自带 `scripts/prepare-apfs-inputs.py` 重新解出（纯 Python：zip/lzma/bz2/lzfse，不碰设备，`:1-2`）；扩容/建卷才需要 macOS `diskutil`（见 §5） |

### 2.4 工作区里已有的等价物（不要重复造）

| 需求 | 现成实现 |
|---|---|
| FAT payload 组装（kernel+ADT+toml） | `UniXNU/scripts/unixnu/payload.py`（官方；`UniXNU-kebab-stevedang` 一直在用） |
| boot 镜像（shim+FD+dtb） | `UniXNU-kebab-stevedang/scripts/pack-bootimg.sh`、`UniXNU/scripts/unixnu/bootimg.py` |
| 只换 FV/payload 的原地重打包 | `GFander-kebab/scripts/repack-firmware.py` |
| 存储 ABI 头 | `UniXNU/scripts/prepare-storage-headers.py`（按 IOStorageFamily 提交 `7edb88f…` 生成 `build/storage-abi/include/…`） |
| prelink 工具 | `GFander-kebab/scripts/p1-run/prelink-fix/emit_prelink.py`＋`native_prelink.py`（本机已能跑通） |

### 2.5 公开仓库检索结论

- `GFander/UniXNU-kebab` 是公开仓库（本工作区 `GFander-kebab` 的 `origin`），
  `kebab-UEFI` 也是公开的（`GFander/kebab-UEFI`）——但两者都**不含**上面 4 个打包脚本，
  也不含 DarwinBoot 的 16K 源码（`kebab-UEFI/README.md:60-84` 明说"内核不在这里，见
  kebab-dev-ios16 那个仓库"，而该仓库名在工作区没有对应克隆）。
- UniXNU 官方设备页确认这条线是 16 KiB / iOS 16.7.16：
  [unixnu.com/devices/kebab](https://unixnu.com/devices/kebab)（外部资料，仅作状态佐证）。
- 结论：**不存在可直接下载的同源实现**；缺失脚本只能"按已记录判据重写"（标注自研）或放弃该环节。

---

## 3. 固件 / loader 组合与 boot_args 布局

### 3.1 三个固件仓库的关系

| 仓库 | 是什么 | 关键事实 |
|---|---|---|
| `Mu-Silicium-gfander` | 上游 Project-Silicium `42fe563` + kebab 包（`Platforms/OnePlus/kebabPkg`） | 产出 **35 MiB** FV（36,700,160 B）；`kebab.dsc:91-98` 把 payload FAT 放 `FD_BASE+0x300000`；`XnuConfigFat12.img`（512 KB）里含预编译 `XNUPAY.EFI` |
| `kebab-UEFI` | GFander 自己的 UEFI 仓库（`GFander/kebab-UEFI`，base `6c67550`，+38 提交） | 以 **patch 集**形式维护（`patches/0001…`＋`9999-worktree.patch`），`src/` 只放自己改的文件；预编译 `DarwinBoot.efi`(26 KB)/`UniXNU.efi`/`UniXNUDxe.efi` |
| `uefi-kebab` | yecw 的 overlay（`yecw/uefi-kebab`） | 平台包 + 预编译 `KebabRamDisk.efi`（70,144 B）+ 构建脚本；对应 17.x 线 |
| `Mu-Silicium`（工作区） | 我们改过的 17.x 固件树 | 产出 **70 MiB** FV（0x4600000），payload 在 `FD+0x300000`，`MemoryMapLib` 堆 176 MiB，`KebabRamDisk` 读 payload |

三套 FV 尺寸对应三类镜像（实测）：

| 镜像 | 大小 | `kernel_size` | payload 位置/格式 | 例 |
|---|---:|---|---|---|
| GFander 96 MiB | 100,663,296 | `0x300070`（3 MiB FV） | `0x800000`，`XNUPAY01` | `kebabwork/unixnu-kebab-gfander-16k-container.img` |
| gfander 上游 35 MiB | 37,498,880 | `0x2300070` | 无（payload 在 FV 内） | `kebabwork/unixnu-kebab-16k-small.img` |
| 17.x 70 MiB | 74,199,040 | `0x4600070` | FD+`0x300000`，FAT `KEBABESP` | `kebabwork/unixnu-kebab-16k-prelink-fix3-oldfw.img` |

### 3.2 `repack-firmware.py` 的输入与 Nov17 产物对应

`repack-firmware.py` 只做"替换 FV / 替换 payload@0x800000"，所以它要的模板必须满足：
`ANDROID!`、`kernel_size = 0x70 + FV大小`、`0x800000` 处是 payload。
Nov17 的 96 MiB 镜像（`unixnu-kebab-gfander-16k-container*.img`）正是这种模板；
`SILICIUM_UEFI-16k-*.fd`(3 MiB) 是它的 FV 输入。但我们工作区现有的 3 MiB FD
（`SILICIUM_UEFI-b4.fd`、`-bigheap-gfloader*.fd` 等 12 个）**没有一个**与 96 MiB 镜像里的 FV
逐字节相同（sha256 实测全不匹配），说明那批 FV 已被覆盖或从未落盘——**要做回 GFander 方案，
必须先从 `kebab-UEFI`/`Mu-Silicium-gfander` 重新编一个 3 MiB FV**。

### 3.3 8796 的 boot_args 布局（源码推导）

`GFander-kebab/refer/xnu/pexpert/pexpert/arm64/boot.h`：

```
:26   #define BOOT_LINE_LENGTH 608
:54-71 struct boot_args { Revision/Version/virtBase/physBase/memSize/topOfKernelData/Video/
        machineType/deviceTreeP/deviceTreeLength/CommandLine[608]/bootFlags/memSizeActual }
```

自然对齐后：`topOfKernelData`@`0x20`、`CommandLine`@`0x6c`、`bootFlags`@`0x2d0`、
`memSizeActual`@`0x2d8`。对照 1024 布局：`bootFlags`@`0x470`、`memSizeActual`@`0x478`。

### 3.4 两个 loader 的实际布局（反汇编实证）

| loader | 大小 | 写 `memSizeActual` 的位置 | 结论 |
|---|---:|---|---|
| GFander `kebab-UEFI/.../DarwinBoot.efi`（三份副本逐字节相同，sha256 `edecb31a2b9aa956…`） | 26,112 B | 只有 `str x9, [x24, #0x478]`（`llvm-objdump -d` @`0x2450`）；**未见** `#0x2d0`/`#0x2d8` 写 | **1024 布局**：对 8796 内核等于没写 `memSizeActual`；`topOfKernelData(0x20)` 是否写未逐条确认，但旧镜像实测读出 0 的正是它（`HANDOFF-CODEX.md:686-701`） |
| 我们的 `Mu-Silicium/Build/.../DarwinBoot.efi` | 97,792 B | `str xzr,[x22,#0x2d0]` @`0x38a8`、`str x8,[x22,#0x2d8]` @`0x38ac`（另有 `0x3848` 写 `0x478`） | **两种布局都写**：8796 可用 |

源码依据：`UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c:1016`（`Args->TopOfKernelData = Address + Used`）
与 `:1026-1032`（注释明写 8796 的 `0x2d0/0x2d8`，并 `*(UINT64*)((UINT8*)Args+0x2d8)=WindowSize`）。
另有内核侧兜底（`avail_start` 为 0/越界时取 `physBase+64 MiB`）：`HANDOFF-CODEX.md:712-714`。
`topOfKernelData` 的内核使用点：`refer/xnu/osfmk/arm64/arm_vm_init.c:1601-1641`
（`args->topOfKernelData - gPhysBase` 直接参与 physmap/映射，为 0 必挂）。

### 3.5 `prelink-16k.bin` 对 loader 判据的实测

| 判据（`docs/HANDOFF-2026-10-29.md:123`） | 实测 |
|---|---|
| 段数 ≤ 64 | 18 ✅ |
| 跨度 ≤ `0x0fe00000` | `0x04e23000` ✅ |
| 最低段 `& 0x1ffffff == 0x4000` | `0xfffffe0006004000 & … = 0x4000` ✅ |
| 入口在 `__TEXT_EXEC`（`0xfffffe0006454000..0x…6cf4000`） | `LC_UNIXTHREAD` 入口，链接地址由 `scripts/build-xnu-16k-kebab.sh:6,178` 固定 ✅ |

---

## 4. 分阶段补齐计划

### 阶段 P0：把"已验证输入"固定下来（0 风险，不刷机）

| 动作 | 判据 |
|---|---|
| 归档 `prelink-16k.bin`+`prelink-16k.json`+`build/xnu/kernel.macho` 的 sha256 与生成命令 | 与 `docs/BUILD-BASELINE-20261029.md:31-33` 的供体哈希、slide 一致 |
| 把 `driver-standardization/abi/{KebabPrelinkBindings.cpp,IOBlockStorageDevice.h}` 从 `.cache/xnu-work` 复制进仓库 | `audit-storage-abi.py` 能读到 10 条 `.set`；`len(bindings)==10` |
| 在内核构建脚本尾部加"内核不得含 `__CTF`"断言 | `llvm-objdump -h` 无 `__CTF`；否则构建失败 |
| 记录 `check_loader` 判据为脚本（若批准自研） | `prelink-16k.bin` 通过 4 条判据；故意改 slide 的负样本被拒 |

**需要用户批准**：P0 里"重写 check_loader 判据脚本"属于按已记录判据自研，需明确同意；
其余是复制/校验，不需批准。

### 阶段 P1：用"我们自己的 loader + FAT payload"打通 16K 启动（推荐先做）

不碰 GFander 的 `XNUPAY01`/26 KB loader/signed.img，全部走已有官方件：

1. 用 `Mu-Silicium`（70 MiB FV，含 97 KB DarwinBoot）→ `unixnu firmware`；
2. `unixnu payload --kernel kebabwork/prelink-16k.bin`（FAT `KEBABESP`，ADT 用
   `scripts/make-kebab-adt.py`）；
3. payload dd 进 FD 副本 `0x300000` → `pack-bootimg.sh <fd> <live.dtb> <out.img>`（不传第 4 参）；
4. 刷 `boot_b`（用户当次批准）后看串口/USB 日志。

**验收判据**：镜像 ≤96 MiB；`DARWINBOOT: command line:` 出现且参数完整；内核打印出
`[XNU-HW]`/arm_init 标记；`arm_vm_init` 不再因 `topOfKernelData==0` panic
（对照 `HANDOFF-CODEX.md:686-714` 的旧症状）。
**风险**：16K 内核与 17.x 固件的 `KernelConfigTables`/ADT 差异（`dram_size` 已按 8 GiB SKU 改，
`board.toml` 未提交改动）；`make-kebab-adt.py` 是 schema-1 工具，需确认 16K 的
`machine_config=KEBAB` 路径不吃 `devicetree.generate()`。

### 阶段 P2：补齐打包链（若坚持 GFander 的 96 MiB 方案）

| 文件 | 获取途径 | 是否自研 |
|---|---|---|
| `signed.img` | 用已有 96 MiB 镜像（`-container`/`-noassert`）作模板；或从 3 MiB FV 重建后按 `FIRMWARE.md:55-85` 的头部字段拼 | 否 |
| 3 MiB FV | 用 `kebab-UEFI`（base `6c67550`，+38 提交）或 `GFander-kebab/scripts/build-firmware.sh`（`FD_SIZE=0x300000`，`:30`）在本机重建 | 否 |
| `pack-payload.py`（`XNUPAY01`） | **无源码**；只能反推 `XNUPAY01` 头（magic/version/kernel 长度/对齐/ramdisk 长度/32 B 哈希）并用 `refresh_owner_manifest.py` 的 owner 语义校验 | **自研**（需批准）；且 GFander loader 的解析细节未知 → 高风险 |
| `pack-boot.py` | 可用 `repack-firmware.py` 完全替代（`--template signed.img --fv … --payload …`） | 否 |
| 26 KB DarwinBoot | 用我们的 97 KB 替代（需确认它能读 FAT payload 且不需要 XNUPAY） | 否（用自家源码） |

**验收判据**：`repack-firmware.py` 输出的镜像头 `kernel_size=0x300070`、总长 96 MiB、
`0x800000` 起为 `XNUPAY01`；loader 打印 `DARWINBOOT:` 且 `memSizeActual` 生效
（日志/或内核不再 panic）。
**风险**：GFander 的 loader 源码缺失 → `XNUPAY01` 解析只能靠二进制逆向；26 KB loader 的
8796 字段缺失（§3.4）意味着**即使格式对上，内核仍会因 `topOfKernelData=0` 挂**。

### 阶段 P3：userdata/root（20H392 APFS）——最高风险，需单独批准

见 §5。**未获用户明确批准不得执行**；GFander 仓库自身规则也写明
"Never reformat, repartition or overwrite userdata as an incidental development step"
（`GFander-kebab/AGENTS.md`）。

### 阶段 P4：真机验收（每次刷机都需批准）

判据沿用 GFander 记录：`IOBlockStorageDriver → IOMedia → AppleAPFSContainerScheme →
AppleAPFSMedia → System`、System UUID `DADD93F8-…`、`ufsrw=0 rootrw=0` 只读、
串口 `FASTBOOT` 可回引导器（`docs/BUILD-BASELINE-20261029.md:37-41`、
`docs/STORAGE-PLAN.md:69-81`）。

---

## 5. userdata / root 前置（20H392）

### 5.1 参考布局（GFander 实测，`docs/STORAGE-PLAN.md:44-60`）

| 项 | 值 |
|---|---|
| userdata 磁盘容量 | 241,008,750,592 B（229,843 MiB） |
| 主 APFS 容器 | 扩容到 241,008,750,592 B，**与 userdata 等长**，外层不再嵌套 GPT |
| System | 原版 20H392 System 卷，UUID `DADD93F8-DBBF-4B17-A1DF-0F11E64172F7`，占用 5,259,280,384 B，角色 0x1，flags 18/0/8 |
| Data | `4C56203C-CFE8-4DFF-BF8E-BB48D852C936`，20,480 B（空） |
| Preboot | `EF45F98E-9F6C-43DB-B7C6-F418CA77429B`，20,480 B（空） |
| 共享空闲 | 235,612,561,408 B |
| sparse 工件 | 5,385,490,472 B，**仅 RAW + 零 FILL，无 DONT_CARE**，展开=241,008,750,592 B |

输入容器（同文件 `:20-30`）：OS 5,635,047,424 B / 容器 `0e25f331-…`；SystemOS 2,743,074,816 B；
AppOS 10,485,760 B（后两者是 Cryptex 映像身份，不能当作真实 GPT 分区）。

### 5.2 重建步骤（主机侧，参考 `docs/STORAGE-PLAN.md:44-58`）

1. `scripts/prepare-apfs-inputs.py` 从 `ipsw/iPhone10,3,iPhone10,6_16.7.16_20H392_Restore.ipsw`
   解出 OS/SystemOS/AppOS 三个 APFS 容器（NYXB 校验）→ `apfs-inputs-20H392-ready/`；
2. macOS 上 `hdiutil attach` OS 容器 → `diskutil apfs resizeContainer` 扩到 241,008,750,592 B，
   `diskutil apfs addVolume` 建 Data/Preboot（无 quota），`diskutil verifyVolume` 三卷；
3. `scripts/export-apfs-sparse.py` 导出 sparse（只用 RAW/FILL 0），展开回读校验 SHA-256；
4. 用户批准后 `fastboot flash userdata`（GFander 记录 22 个 chunk 全 OKAY）；
5. 刷 `boot_b`，按 §4 P4 判据验收。

### 5.3 不可逆风险（必须先读）

- **当前设备上是 17.x 的 SHNGROOT v2 布局**（`out/kebab/.../userdata-root.img`，头
  `53484e47524f4f54 02…`，9,457,106,944 B），20H392 的 APFS 容器**已经被覆盖掉了**；
  重建等于再覆盖一次 userdata（Android `/data` 同一分区）。
- 容器扩容、Data/Preboot 新建都在主机镜像上做；**手机侧一旦刷入无法回退**到 17.x 布局，
  除非保留旧的 17.x userdata 镜像（当前 `out/.../userdata-root.img` 是唯一副本，重建前必须归档）。
- GFander 自己记录：Data 仍空、未配对，SystemOS/AppOS 与真实 Preboot 引导内容未装配
  （`docs/ROADMAP.md:52`）——**即使重建成功也到不了完整 iOS 16 用户态**，只能验收"System 只读挂载"。

---

## 6. 风险汇总与"不可行信号"

| 风险 | 触发信号 | 处置 |
|---|---|---|
| 26 KB loader 与 8796 不兼容 | 内核在 `arm_vm_init` 前挂、无输出；或日志显示 `avail_start=0` | 换我们的 97 KB DarwinBoot（或按其源码重建 3 MiB FV） |
| `XNUPAY01` 逆向失败 | loader 打印 payload 校验失败/找不到 kernel | 放弃该格式，回到 FAT 方案（P1） |
| 3 MiB FV 编不出 | `build-firmware.sh` 失败 / FV 尺寸≠0x300000 | 用 `Mu-Silicium-gfander` 的 35 MiB 变体或回 70 MiB |
| userdata 重建失败 | sparse 展开 SHA 不符；APFS mount 失败（errno 2/19） | 停止，保留旧 sparse；不重复刷 |
| 16K 内核与 17.x ADT/固件不匹配 | `PANIC`/`memory map` 相关 | 用 `make-kebab-adt.py` 的 schema-1 输出并核对 `dram_size`/`owned_memory_size` |
| 存储 ABI 绑定过期 | `audit-storage-abi.py` 报 `len(bindings)!=10` 或 vtable 槽不符 | 重新从补丁提取；不要手改地址 |

---

## 7. 建议的先后顺序（一句话）

**先做 P0（零风险、把可提取的文件落盘、加两条断言），再走 P1（自家 loader + FAT payload，
用现有 3 个官方脚本就能打到真机）**；GFander 的 96 MiB/`XNUPAY01` 方案（P2）只有在
"必须复现他那条已验证链"时才值得投入，且大概率仍要换成我们的 loader；
userdata/APFS（P3）留到内核能稳定进 `bsd_init` 之后再单独立项、单独批准。

---

## 附录 A：证据索引

| 论断 | 文件:行号 |
|---|---|
| 验证链的 4 个脚本与调用顺序 | `GFander-kebab/scripts/driver-standardization/package-build.py:24-60` |
| 脚本路径是 GFander 机器绝对路径 | 同文件 `:18`（`D:/LOS/HiOS/p1-run/prelink-fix`） |
| 打包链命令与固件布局 | `GFander-kebab/docs/HANDOFF-2026-10-29.md:55-70,120-126` |
| 96 MiB/3 MiB FV 的头部字段与验证判据 | `GFander-kebab/docs/FIRMWARE.md:19,66-82,88-108` |
| 3 MiB FV 构建命令 | `GFander-kebab/scripts/build-firmware.sh:30` |
| prelink 供体哈希/slide/early-init | `GFander-kebab/docs/BUILD-BASELINE-20261029.md:31-33` |
| 已验证打包流程与只读门控 | 同文件 `:33-38` |
| userdata/APFS 容器与三卷 | `GFander-kebab/docs/STORAGE-PLAN.md:20-30,44-60,69-81` |
| userdata 不可整体重刷、checkpoint 261 | `GFander-kebab/docs/BUILD-BASELINE-20261029.md:39-41` |
| Data 空/未配对 | `GFander-kebab/docs/ROADMAP.md:52` |
| 预编译 DarwinBoot 嵌入方式 | `kebab-UEFI/patches/9999-worktree.patch:317-321`；`kebab-UEFI/README.md:80-84` |
| `XNUPAY.EFI` 预编译说明 | `Mu-Silicium-gfander/Platforms/OnePlus/kebabPkg/kebab.dsc:91-98` |
| 8796 boot_args 布局（608） | `GFander-kebab/refer/xnu/pexpert/pexpert/arm64/boot.h:26,54-71` |
| `topOfKernelData` 内核使用点 | `GFander-kebab/refer/xnu/osfmk/arm64/arm_vm_init.c:1601-1641` |
| 我们 DarwinBoot 的 8796 修正 | `UniXNU/drivers/DarwinBoot/DarwinBootPkg/Driver/DarwinBoot.c:1026-1032` |
| `topOfKernelData=0` 历史症状与修法 | `HANDOFF-CODEX.md:686-720` |
| 10 条固定存储绑定 | `GFander-kebab/patches/xnu-8796-kebab/0173-z-kebab-prelink-storage-inputs.patch:52-72` |
| 存储 ABI 审计要求 10 绑定/22 槽 | `GFander-kebab/scripts/driver-standardization/audit-storage-abi.py:38-45,70-75` |
| pack-bootimg 的 payload 限制 | `UniXNU-kebab-stevedang/scripts/pack-bootimg.sh:38-49` |
| 16K 链接地址/16K 页 | `GFander-kebab/scripts/build-xnu-16k-kebab.sh:6,178` |
| loader 判据（段数/跨度/对齐/入口） | `GFander-kebab/docs/HANDOFF-2026-10-29.md:123` |
| 公开仓库不含这些脚本 | `GFander-kebab` 的 `origin`=GFander/UniXNU-kebab；`kebab-UEFI/README.md:60-84` |

## 附录 B：Nov 17 产物与固件对应

| 产物 | 大小 | 布局 | 对应 FV |
|---|---:|---|---|
| `unixnu-kebab-gfander-16k-container{,-v2}.img` | 100,663,296 | `kernel_size=0x300070`，payload@0x800000=`XNUPAY01` | 3 MiB（`SILICIUM_UEFI-16k-*.fd` 系列；与现存 FD 逐字节均不同） |
| `unixnu-kebab-16k-{small,noufs,min}.img`、`-gfander-16k-fix.img` | 37,498,880 | `kernel_size=0x2300070` | `Mu-Silicium-gfander` 的 35 MiB FV |
| `unixnu-kebab-16k-fix*.img`（多数） | 74,199,040 | `kernel_size=0x4600070`，payload 在 FD+0x300000 | 17.x 70 MiB FV（`-oldfw`/`-fast`/`-nd` 变体） |
