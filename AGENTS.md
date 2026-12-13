# 接手一首作品

先读 [设计入口](design/README.md) 和目标项目的 `brief.md`。命令在项目根目录运行，带 `--json` 可读取结构化结果。使用 `./orchestrate capabilities`、`projects list`、`styles list`、`instruments list` 和 `techniques list` 查实际能力。完整示例见 [README](README.md)。

## 乐团与成品元数据

**星界爱乐乐团 Astral Philharmonic** 是 AI 虚拟乐团。视觉主体是星穹音乐厅里的数字乐团，星弦徽记用竖琴弦勾出 A，中央悬一颗四芒星。沿用深空蓝、白金和冰蓝光，避免人类指挥或个人偶像。使用[头像](artwork/astral-philharmonic/avatar.png)、[宽幅头图](artwork/astral-philharmonic/astral-concert-hall.png)和[方形头图](artwork/astral-philharmonic/astral-concert-hall-square.png)。

- WAV、MP3 成品的艺人和专辑艺人均写为单一署名 `星界爱乐乐团 Astral Philharmonic`。备注只写 `诞生于数据，演奏于星辰之间。`，不追加 AI 身份、制作编号或署名。保留作曲者，采样来源、作者与修改说明另列。
- 交付前在 `project.json` 核对专辑、各版本曲名和曲序，见 [spiral 示例](projects/spiral-flow/project.json)。按作品原文保留大小写，用编制区分版本，避免工程编号。缺少专属 `cover.png` 时嵌入方形头图。未确认的日期、版权方和发行编号留空。
- 用 `check --json` 复核 `metadata`，交付后用 `verify` 或全专辑 `album 项目 --json` 回读。上传资料按作品分开列出原唱、词曲、本版编配和演奏。保留旋律的器乐翻奏在包含翻弹的表单中选翻唱、录音室、纯音乐。保留采样署名，单独确认授权与 AI 声明。底稿、试听、原曲和历史归档不批量套用。修改已有交付文件先备份，核对 PCM 数据不变。

## 创作与改编

1. 用 `new` 建独立项目。默认示例是《灯舟》，要换成委托作品的谱面。先写明听感、是否允许移调或重写、需要保留的段落、参考录音的具体时间。自由文字需要 Agent 转化为音乐决定。
2. 先听 `base` 钢琴底稿，复核旋律、和声与弱起。换风格使用 `migrate` 或 `--style`，直接复用底稿。旧成果从 `--base` 或 `new --from` 接续。不要改写归档快照。
3. 风格包负责可跨曲复用的选择。单曲过门、对唱和段落例外留在项目。需要新风格时用 `styles draft`，复核未解释的文字、参数来源和参考选段，用 `compare` 对照原型与草稿。先在《灯舟》和目标曲上听辨，再用 `styles publish` 保存有依据的结论。
4. 用 `check` 查看主奏、段落与声部。优先试听开头、转折、重复副歌、弱奏和尾音。完整交付执行 `build`、`verify`。乐句调整后用 [transitions](README.md#逐音复测) 复测整曲，核对音区、音头、交界、音色和伴奏，等响度回听整句再定稿。局部渲染有独立增益。默认给 WAV，按需另存 MIDI、MusicXML 或 MP3。
5. 爱乐用 `philharmonic`，按乐句轮换主奏。琴筝合奏用 `qin-zheng`，保留录音署名。钢琴独奏用 `concert-piano`，钢琴与完整弦乐团协奏用 `piano-concerto`。对照首次副歌、弱奏和终段，听钢琴主线是否清楚。`base.wav` 供校谱。复现 V4 或 V6 原作时用对应项目的默认风格。先看对应的 `STYLE.md`。主版默认纯器乐，若选择无词合唱，在制作和验证时加 `--choir`。速度由作品底稿决定。
6. 新机器优先选 portable。本地脚本只在确信来源可信时启用。不要把原始参考曲、个人音源或缓存打进源码包。更改引擎后执行 `./orchestrate test` 和相应的真实渲染，记录尚需听辨的风险。

## 按录音制作

《spiral》三首定稿从 [spiral-flow](projects/spiral-flow/brief.md) 接续。V6 用于同底稿对照。单曲的拍位、音符和增益留在作品里。

需要重谱时先读 README 的录音校谱章节。把人声、钢琴双手或游戏主题分开检查。用三种底稿试听核对首次进入、转调和再现。按源谱定好乐句后再切换风格。爱乐以独奏交接为主，动画交响用 `acg-symphonic`。交接时先听单线与内声，核对配器报告中的原谱音程、实际音程和音区竞争。保留有意的休止和对唱，避免伴奏突然加倍、跨音区折返或抢在管乐之前冒出。单曲钢琴过门优先写入作品的钢琴乐句谱。风险点应回听，机器检查不评判音乐性。
