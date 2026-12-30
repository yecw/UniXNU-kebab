# 仓库整理与规范差距

## 2026-12-30 · 16K 入口

[官方布局迁移计划](OFFICIAL-LAYOUT-MIGRATION.md) 与 [原版 IOSurface 计划](IOSURFACE-MIGRATION.md) 共用格式 2 的 [board.toml](../board.toml) 和 [8796 清单](../patches/xnu/series)。生产路径仍用 `scripts/make-kebab-adt.py`，独立 DTS 与生产 ADT 的等价性尚待验证。根目录的 15 个 gitlink 保留原提交。下表记录历史差距。

## 历史整理记录

2026-10-31，以实机验收 0460 为功能基线。本次整理不改变源补丁、配置、ABI、镜像或手机数据。

后续 0463 的公开文件沿用此布局：源码补丁、可重跑测试和经审阅收据分别归位；
最新数量及实机状态见 [STATUS](STATUS.md)。格式 2 和统一构建入口差距仍未完成。

## 本次整理

- 重写根 README：累计功能、当前限制、里程碑和证据入口集中展示，移除反复叠加的过时“最新进度”。
- 更新 `docs/STATUS.md`，新增 `docs/README.md` 文档导航和 `docs/DEVELOPMENT.md` 实际开发约定，根 `AGENTS.md` 指向这些规则。
- 把原 README/STATUS/MIGRATION/RESUME 的完整原文放入 `docs/history/`；根 MIGRATION/RESUME 改为稳定导航。归档是历史原文，不继续维护其中旧“当前状态”和相对路径。
- 根 `doc-section.md`、`msg-0132.txt` 是早期触摸正文草稿和提交说明，移入 `docs/history/`。根 0132 补丁与 `patches/xnu-8796-kebab/0132-kebab-touch-power-identity.patch` 逐字节相同，移除重复根副本，规范目录内的有效补丁及其哈希保持。
- 补充少量已核对的历史硬件 nonce、APFS-only、SMP/内存证据，明确其版本和局限；不把 0461 候选标作已实机通过。
- 新增本地配置/缓存/输出目录忽略规则。既有私人工作台和未审核的未跟踪资料不批量纳入源码发布。

## 与当前上游模板的差距

[官方设备仓库说明](https://unixnu.com/zh/porting/device-repository)和[已有仓库迁移指南](https://unixnu.com/zh/porting/migration)定义了新版设备描述与记录流程。本仓库仍有历史布局，不能声称完成新版规范迁移：

| 项目 | 实际状态 / 后续要求 |
| --- | --- |
| `board.toml` | 仍为旧格式与早期 standalone 入口；需将真实 prelink/OS profile/组件输入迁入新格式，并从全新目录构建、上机复验 |
| `porting.toml` / Porting record CI | 尚未建立完整结构化记录与已通过的官方工作流；本文和 JSON 收据不能冒充该检查 |
| 板级 DTS / SoC 分层 | 生产路径仍是 `scripts/make-kebab-adt.py`。即使补入 `dts/kebab.dts`，在编译并与当前 ADT 对照前也不是生产生成器。共享 SoC、设备 DTS 和组件边界迁移需单独验证 |
| `patches/xnu/series` | 当前回放器实际使用 `patches/xnu-8796-kebab/` 的文件名排序；不能改路径后不更新并验证生产构建入口 |
| 驱动组件 | `drivers/` 有 CPU/控制台子模块，其他部分仍通过补丁内建；跨仓组件化及版本固定不等于当前已全部完成 |
| 固定输入和复现 | 已有源码逐文件回放、构建及实机收据；完整 SDK/KDK/供体/工具链和私有设备配置仍需独立准备，统一新环境构建入口未验收 |
| 历史文档 | 保留当时实测和失败证据，当前状态集中在 STATUS；旧文档不整体覆盖或伪装为最新结果 |

本次先完成文档职责、历史归档、证据导航和受控发布。上述会改变实际构建/组件选择的迁移是后续工程任务，不能在整理文档时顺手改配置后宣称通过。
