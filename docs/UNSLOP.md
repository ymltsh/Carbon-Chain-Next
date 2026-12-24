# Unslop · 视觉质量复核（历史）

以下记录的是当时的视觉精修和实测，当前生产视觉已迁移至 [Corporate Clean](UI_DESIGN.md)。

方法来自 Damir Sokolovsky (@heydamir) 的 [Unslop](https://github.com/heydamir/unslop/tree/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd)，固定版本 `7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd`，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。本轮阅读了 [SKILL](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/SKILL.md)、[signs](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/signs.md)、[CJK](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/cjk.md)、[tokens](https://github.com/heydamir/unslop/blob/7b01aa91a3f0074dadc00d6d4b3d098ab12dcbfd/skills/unslop/references/tokens.md) 及 refs、visuals，并查看其 dashboard 改造参考图。本项目独立应用并调整审查方法，未复制参考图、源代码或安装/执行项目脚本。

## 方向与审查判定

起点为 main `309445d27be8c6e970475e9b51873211a82f6c51` 的实际生产构建，用同一个合成场景和真实 Chromium 先截图、再测量。判定为**轻度精修**；既有独立通信端和控制台、石墨灰/蓝色中性风格、任务分离均保留，不做第四次大改版。

- Product：私人跨世界笔友通信。
- Character：安静、精确、有人情味。
- World：实际信件与文字本身构成阅读场景，不用印章、信封插画或纸纹。
- Moments：阅读聚焦一封真实信的来向、发信者与时间；控制台只呈现真实 catalog。
- Signature：简洁统一的信件标题和有呼吸感的正文，而非装饰。

| 审查项 | 起点观察及取舍 |
| --- | --- |
| 色彩、表面 | 无模板渐变、发光、夸张配色；保留已验收中性色和语义状态色，淡化无必要图标底块与阴影 |
| 字体 | 540/550/580/640/650/680/720/750 等不一致字重；系统字体在相同段落混用 CJK 与拉丁 face；改用本机 CJK 优先、真实 400/500/700 |
| 间距 | 57px 壳等任意奇数尺寸；统一 4px 级差与 2px 微调，主交互保持 44px |
| 图标、文案 | 来信身份重复、部分说明冗长、控制台数字与图标重复；不依赖颜色表达状态，原信不是待改文案 |
| 布局与组件 | 不新增页面，控制台重复统计卡合并为分隔行；正文限宽，移动优先内容 |
| Hero、模板入口 | 非落地页，无 hero 与销售口号；真实空库、无伪造示例数据，既有任务入口足够 |
| Visuals | 内容本身就是主视觉，不加图像、纹理或装饰 |
| Motion | 无循环动作；统一短时 paint 变化，保留 reduced-motion |
| 多语言 / RTL | 此版中文界面，CJK 规则优先；根据显式语言配置设置排版 locale，不猜原信语言；未验证 RTL 布局 |

## 九步应用次序

1. **Spacing**：桌面/移动头部 64/56px，常用间距对齐 4/8/12/16/24/32px；优先可触达性和合适留白，保留 44px 主控件。
2. **Color**：沿用通过对比测试的石墨灰/蓝语义 token；减少图标瓷砖、装饰阴影。
3. **Icons**：同一 Lucide 图标族、约 1.75 描边，常用动作 18px、次级 16px、品牌 24px、空态 32px，不靠图标独立传达错误。
4. **Copy**：精简真实状态与角色调试文案，统一中文标点；不处理用户信件原文。
5. **Type**：页面 `zh-Hans`，本机 CJK 优先字体栈，400/500/700；16px/1.7 阅读行高、68ch 上限、保留换行及 tabular 日期。明确配置为日语、韩语、繁中时只改变排版 locale 和本机字体，非语义识别。
6. **Layout**：概览统计整合为单一分隔表面，阅读保持来向/发信者/时间；不改变路由和业务作用域。
7. **Details**：去掉来信重复状态，寄信方向及排队、暂停、延后、失败等真实状态继续明确显示，错误内容与重投操作保持；日期用 `time` 元素。
8. **Visuals**：无新增视觉资产；实际信件内容保持主视觉。
9. **Motion**：统一 140ms 反馈过渡，只改变颜色等 paint 属性，保留减少运动偏好，不加动效层。

## 对照：同一合成场景的实际浏览器渲染

以下未含真实用户资料，来自各轮独立临时信箱、真实 API 和本机模型替身；图片仅用于文档，不打包入产品。

| 场景 | 起点 | 精修后 |
| --- | --- | --- |
| 空库控制台：统计不再重复套卡 | ![before](unslop-before/02-console-empty-light.png) | ![after](unslop-after/02-console-empty-light.png) |
| 桌面深色阅读：单一身份与适度行长 | ![before](unslop-before/04-mailbox-dark.png) | ![after](unslop-after/04-mailbox-dark.png) |
| 深色模型配置：统一节奏与权重 | ![before](unslop-before/06-models-dark.png) | ![after](unslop-after/06-models-dark.png) |
| 手机阅读：同样可触达、减少多余纵向空间 | <img src="unslop-before/10-mobile-reading.png" width="220" alt="精修前"> | <img src="unslop-after/10-mobile-reading.png" width="220" alt="精修后"> |

Chrome 158.0.8127.0 实测（1440 桌面/390 移动、合成中英文长信）：

| 指标 | 起点 | 精修后 |
| --- | --- | --- |
| 桌面/移动壳头部 | 57 / 57px | 64 / 56px |
| 桌面正文实际宽度 | 713.84px | 603.83px |
| 同一移动正文实际宽度/高度 | 316 / 858.22px | 316 / 788.44px |
| 16px 正文 line-height | 29.6px | 27.2px |
| 选中来信身份标记 | 2 | 1 |
| 主要写信触控高度 | 44px | 44px |
| CDP 正文平台字体 | NotoSansCJKsc-Regular 279 glyphs + NotoSans-Regular 317 glyphs | NotoSansCJKsc-Regular 596 glyphs |

`CSS.getPlatformFontsForNode` 另实测配置日语/韩语/繁中采用本机 NotoSansCJKjp-Regular、kr-Regular、tc-Regular，各 596 glyphs。界面字重 500 在该本机字体实际映射 Regular，700 映射 Bold；没有下载 webfont，也没有强造不存在的字体字重。本机缺字时继续平台 fallback；不保证其他设备具有同样字体。模型语言、语义和信件逐字原文不变。新脚本确认所有寄信状态、失败详情、长文本原文与保留换行，且没有外站浏览器请求或模型配置。

## 复测

```sh
.venv/bin/python -m unittest discover -s tests -v
(cd web && npm ci && npm run build)
export CHROMIUM_BIN=/path/to/chromium
for s in drafts creative study agency_panel agency_e2e recovery inbox_pages ui_redesign unslop; do
  PYTHONPATH=. .venv/bin/python tests/browser_${s}.py || exit 1
done
```

`CCN_UI_SHOTS=/tmp/ccn-unslop-after` 可用于 `browser_ui_redesign.py` 产生完整实拍。新 typography 测试在本地有 Noto CJK 的 Chromium 验证了实际字形，平台字体名随本机不同，重跑需要记录而非假定已安装。历史起点的同一测量脚本可将 tests/browser_unslop.py 拷入独立基线工作区后运行 `--baseline`。实际验收见 [ACCEPTANCE](ACCEPTANCE.md)；只检验选定 token 对比、浏览器焦点、触控模拟、320–1440px 视口等，不是全部 WCAG、屏幕阅读器、真实手机、系统输入法或长期真实信件体验验收。
