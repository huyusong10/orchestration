# Orchestration

用一份底稿编出多种音乐。Agent 负责写旋律、和声与曲式，决定哪些乐句要保留、哪些需要特殊配器。工具集把选择落实为乐谱、器乐演奏、混音与可复现的成品。

- **先听风格差异**。用《spiral》的同一句副歌或 6/8 拍原创短曲《灯舟》对照不同预设。爱乐用 `philharmonic`，钢琴独奏用 `concert-piano`，钢琴协奏用 `piano-concerto`，琴筝合奏用 `qin-zheng`。V4 和 V6 原项目使用 `stage-grand`，V3 用 `stage-light`。
- **继续做一首曲子**。先看作品目录的 `brief.md`，运行 `check` 查时间和段落，再用 `preview` 听局部。
- **交给新 Agent**。从 [AGENTS.md](AGENTS.md) 和 [设计入口](design/README.md) 开始。乐谱、风格与配器规则均随源码交付。

## 先做一次

进入项目根目录。这台 Mac 上的路径是 `~/dev/orchestration`。源码包解压后也可从新目录运行。

```sh
./orchestrate capabilities --json
./orchestrate test
./orchestrate build lanterns
./orchestrate verify lanterns
./orchestrate build spiral-flow
./orchestrate verify spiral-flow
```

命令会打印成品路径。所有完整项目默认导出 **44.1 kHz 立体声、24 位 PCM WAV**，同时归档钢琴基础音轨、底稿、有效风格配置与报告。旧命令 `./orchestrate all` 仍制作 V2。新项目请用 `build 项目名`。

### 《spiral》三首专辑定稿

从 [spiral-flow](projects/spiral-flow/brief.md) 接续交响、钢琴独奏和钢琴协奏三首。三版共用 V6 底稿，沿用 studio 三角钢琴和 airy 空间。舞台版保留双竖琴和大型乐队，钢琴两版共用作品乐句谱。下列命令按专辑曲序制作，再逐首核验并列出可交付的 WAV。已有成品只需最后一行。

```sh
./orchestrate migrate spiral-flow stage-grand concert-piano piano-concerto
./orchestrate album spiral-flow --json
```

### V6 音乐会版

[《spiral》V6](projects/spiral-v6/brief.md) 沿用 V5 的 122 BPM 底稿和 V4 的 `stage-grand` 配器。钢琴与双竖琴引出主歌，第一次全奏直接接在四小节引子后。弦乐、木管、铜管和钢琴按乐句轮换，在原曲的段落内写出回应和过门。用下面的命令分别试听序曲及收尾。

```sh
./orchestrate preview spiral-v6 --section prologue --beats 48
./orchestrate preview spiral-v6 --section hush --pickup 2.5 --beats 72
```

### 在同一份底稿上切换音乐会风格

| 选择 | 听辨重点 |
| --- | --- |
| [爱乐](styles/philharmonic/STYLE.md) `philharmonic` | 将 V6 的钢琴与双竖琴序奏、多家族接力、反拍短弓、留白和尾声再现移植到当前底稿。默认纯器乐。 |
| [钢琴独奏](styles/concert-piano/STYLE.md) `concert-piano` | 全曲一架钢琴。首次副歌用低音八度、内声与右手和弦展开，弱段保留 V6 的轻触与短答。 |
| [钢琴协奏](styles/piano-concerto/STYLE.md) `piano-concerto` | 钢琴贯穿主旋律，弦乐在长音和弱起之间接句。弱奏留给钢琴，终副歌与完整弦乐团合流。 |
| [琴筝和鸣](styles/qin-zheng/STYLE.md) `qin-zheng` | 古琴与古筝交换主奏，允许双琴分层叠录。第一遍副歌即展开，弱段古琴独奏，终段合流。 |

```sh
./orchestrate new my-concert --brief "爱乐乐团"
./orchestrate new my-recital --brief "钢琴独奏"
./orchestrate build spiral-flow --style concert-piano
./orchestrate verify spiral-flow --style concert-piano
./orchestrate build spiral-flow --style piano-concerto
./orchestrate verify spiral-flow --style piano-concerto
./orchestrate compare spiral-flow concert-piano piano-concerto --section refrain-1 --pickup 2.5 --beats 28
./orchestrate build spiral-v6 --style qin-zheng
./orchestrate verify spiral-v6 --style qin-zheng
./orchestrate compare spiral-v6 stage-grand concert-piano qin-zheng --section hush --pickup 2.5 --beats 35
./orchestrate migrate snowy-village philharmonic concert-piano
```

用 `new` 或 `styles draft` 时，单独一项「爱乐」「东京爱乐」「philharmonic」选择音乐会编配，「钢琴版」「钢琴独奏」「solo piano」选择独奏，「钢琴协奏」「钢琴协奏曲」「piano concerto」选择协奏，「古风音乐会」「琴筝和鸣」「qin-zheng」选择琴筝合奏。不同意见用逗号隔开。显式风格和参考录音匹配优先。普通新项目沿用动画交响。`piano-nocturne` 另有弦乐伴奏，`base.wav` 用于听辨底稿。

可重制的五首双版本作品为 [MapleStory](projects/maplestory/brief.md)、[Snowy Village](projects/snowy-village/brief.md)、[M@STERPIECE](projects/masterpiece/brief.md)、[南エリアを歩く](projects/south-province/brief.md) 和 [君の知らない物語](projects/kimi-no-shiranai-monogatari/brief.md)。已提供整理好的谱面，各版本共用旋律、和弦、段落和速度。也可换成钢琴协奏。重制无需原录音。新录音仍需先听辨和整理乐谱。

[《spiral》V5](projects/spiral-v5/brief.md) 按 LONGMAN 录音的速度重写，采用 122 BPM。四小节内从拨弦转入大提琴。第一主歌、第二主歌与桥段保留低声部和高声部的音区变化。开头的吉他由钢弦模型与竖琴采样合成。主旋律或完整伴奏均由乐谱重奏。制作成品无需参考 MP3。

### V4 大型舞台音乐会版

```sh
./orchestrate check spiral-v4 --json
./orchestrate preview spiral-v4 --section prologue --beats 48
./orchestrate compare spiral-v4 stage-light epic-cinematic stage-grand --section overture --pickup 2.5 --beats 34.5
./orchestrate build spiral-v4 --choir
./orchestrate verify spiral-v4 --choir
./orchestrate new grand-concert --from lanterns --style stage-grand
./orchestrate build grand-concert
```

V4 主版用纯管弦乐。附加 `--choir` 选用独立的高、低无词合唱声部。已有合唱设置大于零时沿用它，否则取 0.82。制作与验证请使用相同选项，可在 `check`、`preview`、`doctor`、`midi` 和 `mp3` 使用。两个版本共用钢琴基础音轨，各自保留母带和校验记录。合唱来自采样，按乐谱演奏，不需要提取原唱。详见 `projects/spiral-v4/brief.md`。

`stage-grand` 的配器以小节和乐句为单位组织短弓、内声、低音、木管对话、铜管、双竖琴和打击乐。段落的 `layers` 用于额外叠加其他技法。两种音乐会预设都保留底稿曲速。需要变速时，编辑作品的 `bpm` 或 `tempo`。风格中各维度为 0–1，调整时先只动一两项。

| 参数 | 主要用途 |
|---|---|
| `agility`、`drive` | 控制短弓、快速回应及弱拍推动力 |
| `grandeur`、`drama` | 决定低铜管、圆号、滚奏与重音的进入和强度 |
| `brilliance`、`color` | 控制高音叠奏、琴键与木管色彩 |
| `warmth`、`intimacy` | 调整低弦支撑和轻段的编制 |
| `polyphony`、`contrast` | 控制独立副线和句内力度起伏 |
| `choir` | 默认 0 关闭，大于零时按段落加入元音合唱 |

```sh
./orchestrate styles draft new-stage --from stage-grand --brief "明快，灵动，层次丰富，华丽，纯器乐" --set 'concert.grandeur=0.78'
./orchestrate styles check new-stage
./orchestrate compare lanterns stage-grand new-stage --section lights
```

`check` 和成品报告给出实际启用的声部数、谱面同时发声的声部峰值、音区、速度与演奏事件。分部及奏法可以共用录音。声部数不等于人数或导出的音频文件数。参考选段和试听判断保存在 `styles/stage-grand/STYLE.md` 与 `source.json`。单曲的独有引子、呼吸及对唱写在作品里。

### 环境与音源

入口脚本通过 uv 和 `uv.lock` 准备 Python 3.12 环境。FFmpeg 随依赖提供。首次渲染时下载校验缺失的公开采样，之后可离线运行。解压包不含采样、录音或虚拟环境。长篇全乐团渲染建议留出约 3 GB 临时空间。

| 选项 | 用途 | 所需采样 |
|---|---|---|
| `portable` | V4、V5、V6、新项目和《灯舟》的默认选择 | VSCO CE，575 个文件，约 736 MB |
| `hybrid` | 本机制作《spiral》V3 | VSCO CE，346 个文件，约 490 MB，另加本地 GarageBand |
| `legacy` | 原有 V2 命令 | VSCO CE，313 个文件，约 439 MB，另加本地 GarageBand |

V4、V5 和 V6 使用免费采样，默认不需要 GarageBand。新声部按需补齐。西洋乐器扩展约 259 MB，来自 [Sonatina Symphonic Orchestra](https://github.com/peastman/sso/tree/32bbdb169aef636b8216029a2e056424ba7c2abb) 和 VSCO CE。SSO 原作者 Mattias Westlund，后续维护见链接。采样清单和来源说明在 `orchestra/grand.tsv`、`SSO-LICENSE.txt` 与 `VSCO-LICENSE.txt`。如需预先下载并离线使用，运行 `./orchestrate fetch --backend portable --grand`。默认构建只取缺少的相关分部。缓存按来源分开。

琴筝合奏按需下载两份 Freesound 录音预览，共约 23 MB。详见[采样来源与修改说明](styles/qin-zheng/STYLE.md)。音源不随源码分发，已缓存并校验后可离线重制。

复现旧版 V3 时，新机器先运行 `./orchestrate fetch --backend portable`，再运行 `./orchestrate doctor spiral-v3 --backend portable` 和 `./orchestrate build spiral-v3 --backend portable`。后续验证、试听、转 MP3 时也选相同后端。两套音源使用同一乐谱，音色会变，分别保留输出。无采样也可检查和编辑乐谱、交换旋律、输出 MIDI。

[VSCO CE 固定版本](https://github.com/sgossner/VSCO-2-CE/tree/440300901dfe9275fd84e0b7763af1f8443ae62e)的清单与许可在 `orchestra/`。两个清单共用 `.cache/vsco/`，按长度和 Git blob 摘要检查。默认只读本机 `/Library/Application Support/GarageBand/Instrument Library/Sampler/Sampler Files`，可通过 `ORCHESTRA_GARAGEBAND` 改目录。个人录音只在本地分析，不上传。采样下载仅向固定公共库请求清单中的文件。

## 选择音色和空间

同一份乐谱可以切换发声方式。旧项目没有录音设置时沿用 classic，新项目预设 light。《spiral》V6 的三首专辑曲采用 studio 和 airy。旧音色可以通过 `--quality classic` 复现。校谱钢琴与原有底稿快照保留原有音源。

| 质量 | 音源、演奏和空间 |
|---|---|
| classic | 沿用原来的音源选择、演奏与混音 |
| light | 使用原有采样，增加分乐器触键、力度映射、延音、交接和空间。钢琴仍为 VSCO 立式琴 |
| studio | 在 light 基础上，有钢琴演奏时启用 Yamaha C5 三角钢琴，含 16 个力度层、逐键回弹、分音区琴弦释放和踏板录音 |

```sh
./orchestrate instruments list --json
./orchestrate fetch --salamander
./orchestrate preview spiral-v6 --style concert-piano --section hush --pickup 2.5 --quality studio --space airy
./orchestrate build spiral-v6 --style concert-piano
./orchestrate verify spiral-v6 --style concert-piano
```

查看、试听、比较、迁移及制作项目成品时可选 `--quality`。light 和 studio 可选 `--space close|chamber|hall|airy`，分别为近场、室内乐、大厅和透明长余响。复验用同一组参数。使用 studio 制作有钢琴的作品时，初次渲染按清单补齐约 748 MB 的 [Salamander Grand Piano v3](https://github.com/sfzinstruments/SalamanderGrandPiano/tree/3382bf9496bba2486f5ab0de55a264d1dfc38404)。原录音为 Alexander Holm，FLAC 版由 kinwie 整理。工具使用自有映射、重采样、叠录和混音，按 [CC BY 3.0](orchestra/SALAMANDER-LICENSE.txt) 保留署名。缓存通过校验后可以离线重建。`check` 无需下载音源，`doctor` 仅核验。

在项目或单个编配项中写入 `recording` 可保存选择。例如下面的设置使用轻触钢琴，同时把它在混音中的音量提高 1 dB。

```json
{
  "quality": "studio",
  "space": "airy",
  "pedal": 0.85,
  "resonance": 0.62,
  "players": {"piano": {"touch": 0.92, "gain_db": 1}}
}
```

`pedal` 和 `resonance` 为 0–1 的踏板深度和共鸣量。各乐器可分别调整起奏力度 `touch` 0.35–1.6、释放时长倍率 `release` 0.3–1.8、立体声宽度 `width` 0–1.3 与增益 `gain_db` −18 到 9 dB。乐器有几档真实录音取决于音源。演奏参数不会凭空产生未录制的奏法。

制作报告的 `performance` 按乐器列出采样数量、力度范围、钢琴用层、同音重复、移调和短录音风险。移调统计以录音根音为准。乐句内的实际音程另看 `review`。琴筝音源限制见[琴筝和鸣](styles/qin-zheng/STYLE.md)。

### 检查清晰度和余响

light 与 studio 在移调前按播放速度限制带宽，按分部保留起音与高频细节。studio 钢琴独立选择主线与伴奏的触键力度，收紧低音声像。主奏换人时，只在重叠的伴奏频段让出空间。强奏中晚期混响自动减弱，乐句收住后恢复。弱奏需要亮一些时先试听较强的触键。原来的 classic、底稿与历史母带保留。

制作报告中，`levels[].acoustics` 给出各段在相同响度下的分频带电平、峰均比、20 毫秒相邻帧的起音变化及立体声侧中比。`space.room_to_direct_db` 是总线相加、进入总均衡之前的混响与直达声电平差。静音和短段可能没有分段观测。用同类织体、同一乐句检查新旧版，另选风格接近的专业录音作参考。

```sh
./orchestrate reference "当前.wav" --region 40.25,47.35 --against "参考.wav" --against-region 24.1,31.2 --json
```

两侧区间各自可省略，默认整首。选择单声道或双声道录音，至少 2 秒。各自等分为最长 8 秒的窗口，在每个可测窗口按 −20 LUFS 换算双声道总功率，再取各项中位数。`delta_bands_db` 为当前减去参考，仅列两侧采样率都能覆盖的频段。该命令不复制音频，不调整母带。不同曲调、配器、人声和录音条件都会影响数值。回听触键、换弓、强弱交接和尾音，不能用单个频段判定音质。原有不加 `--against` 的风格匹配命令保持原样。

## 艺人和专辑信息

正式音频沿用[星界爱乐乐团的署名与视觉资料](AGENTS.md#乐团与成品元数据)。参照[《spiral》](projects/spiral-flow/project.json)填写 `release.album` 和按顺序排列的 `release.tracks`。用 `./orchestrate check spiral-flow --style concert-piano --json` 查看 `metadata`。每个项目可以用正方形 `cover.png` 覆盖默认头图。修改标签或封面后重新制作并验证，再按需导出 MP3。打包源码时保留 `artwork/astral-philharmonic/`。

`album 项目 --json` 依次核验专辑的各个默认版本，返回 `tracks` 中的曲目元数据、音频指标、WAV 路径和 SHA-256。任意一首缺失或校验失败时先对对应风格执行 `build`。此命令仅在本机读取，不上传。填表前还要核对作品 `brief.md` 中的原作署名及平台选项。

## 底稿与风格迁移

```sh
./orchestrate projects list
./orchestrate base spiral-v3
./orchestrate check spiral-v3 --style piano-nocturne --json
./orchestrate preview spiral-v3 --style intimate-chamber --section refrain-2 --pickup 2.5
./orchestrate migrate spiral-v3 piano-nocturne intimate-chamber
./orchestrate migrate lanterns all
```

每个项目都用 `song.json` 保存主旋律、和弦、弱起、延音、速度、拍号、调性和段落。换风格直接读取这份底稿，不需要从混音里重新识别音符。`base.wav` 是由钢琴演奏旋律、低音和简化和弦的听辨版，与同一底稿下的正式成品起点和时长对齐。

| 相对项目目录的位置 | 保存内容 |
|---|---|
| `outputs/base/<底稿编号>/` | 独立 `song.json`、`base.wav` 和校验记录。只换风格或种子复用同一份。 |
| `outputs/<风格>/<版本编号>/` | 成品 WAV、有效风格 `profile.json` 和制作报告 `report.json`。主动另存的 MIDI、MP3 也在这里。 |
| `outputs/sheets/<底稿编号>/` | 按需导出的可编辑主旋律。 |
| `build/` | 分段试听、等响度对照和切换时间表。 |

改动源谱后会生成新编号。用 `projects list` 查看底稿编号，再给 `migrate`、`build`、`compare` 等加 `--base 编号` 可重用早先的谱面。若要基于旧谱独立发展，运行 `./orchestrate new my-cover --from spiral-v3 --base 5e89f1dd0a7cb930 --style romantic-strings`。首次解压须先运行一次 `base spiral-v3` 归档该编号。新项目独立保存底稿，沿用原项目的曲式与和声，不复制专属配器脚本。

同一版本再次制作会先验证，再替换同名 WAV。归档的基础音轨若遭手动修改会报校验错误。请把修改写进工作目录的 `song.json`，保留归档快照。

## V3 原有的 11 种风格怎么听

下面的命令使用第二副歌的弱起与之后共 16 拍。它先取可用的完整母带，否则局部渲染，再匹配各段的综合响度。每段间隔 0.34 秒，精确时间在同目录 `index.json` 中。

```sh
./orchestrate compare spiral-v3 stage-light acg-symphonic baroque-drive clockwork epic-cinematic fantasy-adventure impressionist intimate-chamber pastoral-winds piano-nocturne romantic-strings --section refrain-2 --pickup 2.5 --beats 16
```

| 随附对照音频起点 | 风格 | 听辨线索 |
|---|---|---|
| 0:00 | `stage-light` 舞台 | 参考东京爱乐与初音未来《舞台》，短弓、木管轮答、切分铃鼓。V3 另有专属声部。 |
| 0:08 | `acg-symphonic` 动画交响 | 弦乐主线、竖琴过渡、渐进齐奏 |
| 0:16 | `baroque-drive` 巴洛克弦乐 | 行走低音和反向中声部 |
| 0:24 | `clockwork` 极简律动 | 钢琴与拨弦错位循环 |
| 0:32 | `epic-cinematic` 史诗电影 | 低弦、铜管重音和定音鼓 |
| 0:40 | `fantasy-adventure` 幻想旅程 | 三分律动、开放五度和长笛 |
| 0:48 | `impressionist` 印象派色彩 | 琴键、竖琴与木管层叠 |
| 0:56 | `intimate-chamber` 近场室内乐 | 独奏木管与弦乐、轻拨奏 |
| 1:04 | `pastoral-winds` 田园木管 | 大管托底，木管和声呼吸 |
| 1:12 | `piano-nocturne` 钢琴夜曲 | 钢琴分解和弦与薄弦乐 |
| 1:20 | `romantic-strings` 浪漫弦乐 | 大提琴副线和分部弦乐 |

这些风格主要改变配器、音区、演奏与声场。曲式、和声和节拍由底稿决定。纯器乐虚拟乐团保留采样本身的发音特征。

## 从参考曲或文字做一个新风格

```sh
./orchestrate styles list
./orchestrate styles show stage-light
./orchestrate reference "/完整路径/参考曲.mp3" --region 8,24
./orchestrate styles draft my-stage --reference "/完整路径/参考曲.mp3" --region 8,24 --brief "轻盈，木管回应，减少铜管"
./orchestrate styles draft soft-hall --from stage-light --brief "温柔，突出竖琴，拨弦主歌" --set 'mix.room=0.62'
./orchestrate styles check soft-hall
./orchestrate compare lanterns stage-light soft-hall --section lights
./orchestrate preview spiral-v3 --style soft-hall --section refrain-2 --pickup 2.5
```

1. **参考录音**。用秒数选一个有代表性的片段，至少两秒。分析输出频带能量、相对动态、起音与立体声宽度。默认与同一首《灯舟》的各预设示例比较，返回距离最小的三个候选。距离越小只表示这些测量越接近。人声、录音、调性和母带也会影响排序。`--from` 明确指定起点时优先采用它。没有录音时按上面的音乐会风格词选择，其他草稿从动画交响开始。
2. **自然语言**。命令行可确定地解释一组中英文短语，包括轻盈、减少铜管、突出木管、突出竖琴、拨弦主歌、明亮、温暖、近场、宽广。单条意见之间用逗号分隔。自由描述和否定条件保留给 Agent 复核，看 `source.json` 的 `unresolved`。解释顺序为基础风格、音频建议、文字、显式 `--set`。列表用 JSON 值整体替换。
3. **调整与试听**。草稿在 `drafts/<id>/`。直接修改 `profile.json` 中的配器与演奏值，或基于它再派生一个草稿。把听感目标、让步和时间点写进 `STYLE.md`。每次先检查，再对比两个作品。原始录音、歌词和旋律不会写入风格包。测量只提供起点，精细配器仍需听辨与创作。
4. **发布与复用**。`./orchestrate styles publish soft-hall --review "写入实际试听结论"` 把已检查的草稿转为本地预设。发布只改本地目录，不联网。用 `./orchestrate build lanterns --style soft-hall` 制作标准例曲，再用 `./orchestrate styles calibrate soft-hall` 把它加入候选库。后续修订可用新标识派生。校准记录只保存摘要和测量，风格或示例谱面变化后过期记录自动跳过。

## 从空白需求写一首

```sh
./orchestrate new journey --style fantasy-adventure --brief "从河畔出发，最后一段拉开视野"
./orchestrate instruments list --json
./orchestrate techniques list --json
./orchestrate check journey --json
```

新项目先提供《灯舟》的可运行示例，供 Agent 替换。把目标、参考和保留项写进 `brief.md`，在 `project.json` 设置曲名、作者、风格、种子和旋律策略。用下列最小底稿替换 `song.json` 即可试写两小节。

```json
{
  "version": 1, "key": "D", "meter": "6/8", "bpm": 126,
  "sections": [
    {"id": "river", "kind": "verse", "bars": [
      ["D", "F#4 A4 D5 C#5:1 A4"],
      ["G A7", "_:1 B4 C#5:1 D5"]
    ]}
  ]
}
```

四分音符恒为一拍，6/8 每小节三拍。每行先写等分本小节的和弦，再写旋律。默认八分音符，冒号后可写小数或分数。`.` 休止，`_` 延长前音。`D/F#` 表示转位。调号用 `Eb`、`F#m` 等记法。后续段落可改拍号、调性和速度。连续渐变速度可参考《spiral》的 `tempo` 表，和分段变速二选一。

### 自由度、保留项和手写声部

- `melody` 设为 `exact` 时保护绝对音高、起点和时值。`octave` 允许移八度，倾向整句平移。`free` 允许项目脚本另写旋律。所有模式仍检查音域、奏法、时窗和 `exclude` 指定的禁用乐器。
- `sections` 按 `intro / verse / build / chorus / bridge / quiet / finale / coda` 定义默认配器。每段的 `leads` 是主奏候选，`layers` 是实际演奏的技法，`intensity` 控制力度，`freedom` 控制偏离首选主奏和默认伴奏音型的概率。0 固定首选，1 在有备选时只取备选。固定种子可复现选择，`--seed` 便于试不同变体。演奏微差也随种子变。
- `performance` 控制起音偏差、短音释放和旋律短音的发音长度。`mix` 控制空间、频带与分组电平。作品的 `arrangements.<风格>.overrides` 先覆盖共用风格，再由 `sections.<段落名>` 覆盖本段。未知参数会报错。详见 [设计入口](design/README.md)。
- 特殊弱起、对答、配器或曲线可通过作品自己的 `arrangement.py` 编写，按风格显式启用。它是可执行的本地 Python，只运行可信项目。独立风格包只含数据与说明。

### 与编曲软件交换

```sh
./orchestrate sheet journey --format midi
./orchestrate sheet journey --format musicxml
./orchestrate new journey-edit --from journey --melody "/完整路径/edited.mid" --track 2
./orchestrate midi journey
./orchestrate mp3 journey
```

`sheet` 单独导出主旋律并回读校验。MIDI 的第一轨是指挥轨，第二轨是旋律。MusicXML 的第一声部含旋律、和弦文字和小节速度。编辑后按原曲小节网格导入单声部 MIDI 或未压缩的 MusicXML。用原项目的拍号、和声、速度和段落，忽略外部速度与配器。复音、装饰音、移调记谱和多声部 MusicXML 需先整理为实际音高的单线谱。精确曲速以源谱和 MIDI 为准。

`midi` 导出完整配器的单端口缩谱，最多 16 个器乐通道。合唱并入中音弦乐，钢弦吉他在 MIDI 缩谱中由竖琴代奏，键盘打击乐和钟琴共用通道，部分同族乐器会合并，听感取决于播放设备。对齐 WAV 时后移 0.24 秒。`mp3` 在已有 WAV 验证通过后另存 320 kbps 文件。两类文件均按需生成。

## 旧版与验证

`scores/` 保留 V2 乐谱与自动化。原有 `all`、`doctor`、`verify`、`midi`、`mp3`、`render melody reed short`、`levels`、`mix`、`master`、`analyze` 和 `preview 110,140` 无项目名时仍用于 V2。完整重制优先用 `all`，`clean` 只清理它的中间文件。历史版本沿用根目录的 `outputs/`。新项目各自隔离。

`./orchestrate test` 不下载音色。成品还须运行 `verify` 检查版本、波形、格式、时长、响度、真峰值和尾音。按段落检查 `report.json` 中的实际主奏、事件密度和响度。旋律是否被遮挡、演奏是否自然仍需试听。

## 从现有录音校谱

先将时钟、和声和曲式整理成一个项目。全程使用本地文件。下面假定当前目录为工具集，提供的是已分离人声。第一拍偏移取决于具体音源。带有弱起的曲目应将弱起小节计入时钟。

```bash
./orchestrate transcribe masterpiece /path/to/vocal.wav --mode vocal --offset 0.777 --range 56 77 --json
./orchestrate base masterpiece --guides --json
./orchestrate check masterpiece --style philharmonic --json
./orchestrate migrate masterpiece philharmonic acg-symphonic
./orchestrate verify masterpiece --style philharmonic
./orchestrate verify masterpiece --style acg-symphonic
```

先检查第一条命令保存的 `candidates.json` 和 `draft.json`。草稿只替换模板主线供比较，不会覆盖项目。核准后把所选音符、分层和校订结果写进工作谱，再执行后续命令。原始谱面要先用 `base` 留存快照。基础钢琴有三种视图，`melody` 独听主线，`harmony` 加低音和和声，`reduction` 用实际音型和内声替换对应区域的默认伴奏。各自母带响度独立，不能直接比较强弱。

分析模式支持 `music` 器乐、`piano` 钢琴和 `vocal` 人声。内置频谱分析可独立运行。器乐和钢琴可另传 `--model` 指向 Basic Pitch 的 ICASSP 2022 nmp.onnx，提供多音候选与音区分层。混音可用 `--separate cpu`、`mps` 或 `cuda` 启动 HTDemucs，首次使用可能下载模型。钢琴模式输入独立钢琴音频。可选分析环境需自行提供适用于设备的 PyTorch、torchaudio、demucs 和 onnxruntime，用同一环境执行 `python -m orchestra`。示例制作使用 torch/torchaudio 2.6、demucs 4.1、onnxruntime 1.20 和 Basic Pitch 0.4 模型。模型和原始音频均不随包分发。已校订谱面的重制仅需默认依赖和乐器采样。

### 乐谱的可选字段

所有拍位从全曲第 0 拍开始，时值以四分音符为 1。小节编号从 1 开始。

| 字段 | 含义 |
| --- | --- |
| `phrases` | 乐句起拍数组，从旋律第一音起，按序排列，必须对应实际音头。 |
| `voices` | 以声部标识为键。每部有 `role` 和 `notes`。角色为 motif、pattern、bass、inner 或 reply。每音写作 [起拍, MIDI 音高, 时值, 0.01 至 1 的强度]。支持和音。 |
| `expression` | [起拍, 力度倍率] 数组。范围 0.5 至 1.4。 |
| `repeats` | [源小节, 再现小节, 小节数, 移调半音数] 数组，仅用于严格再现。 |
| `evidence` | source 表示来源类型，offset 为原曲第一拍秒数。notes 与 chords 是可选的逐音和逐和弦支持度数组。0 至 1 或 null。当前五首用模型音符激活与和弦内音能量比例辅助复查，不能作正确率解释。 |

### 乐句和声部控制

风格的 `ensemble` 可在项目的对应风格 `overrides` 下逐项调整。register 为 source 或 phrase，handoff 为 phrase 或 section。可选 fallback 为 piano 或 section，明确限制主奏时不借额外乐器。density 在 0 至 1 间控制自动织体，answers 可选 space、off 或 open，clearance 为自动伴奏避让的半音距离，motifs 控制来自曲谱的附加声部，lead_db 在 −6 到 6 之间。音色、起音与听觉掩蔽仍需试听。琴筝按同类叠录专门处理密度与止音。旧的专属段落项目可在显式 section 模式下以 ensemble 取 null 复现原段落编配。

### 钢琴乐句谱

先运行 `./orchestrate check spiral-flow --style concert-piano --json` 查看底稿编号。参考 [《spiral》的配置](projects/spiral-flow/project.json)，在作品的 `project.json` 中按需写入 `piano_phrases`。旧工程无需增加字段。

- `base` 为 16 位小写十六进制底稿编号。与当前曲谱不匹配时整组乐句谱不参与编配，换谱后须重新校对拍位。配置适用于钢琴独奏、钢琴协奏和同类派生风格。基础校谱音轨不受影响。
- `passages` 是按顺序排列且不重叠的区间数组。每段有全曲四分音符坐标 `start`、`end`，含起点、不含终点，另有 `notes` 数组，替换该段内开始的钢琴伴奏。每音写作 `[起拍, MIDI键号, 时值, 力度, 可选的秒偏移]`，键号 21–108，时值为四分音符数，音符须在区间内结束。力度 0.01–2.6，偏移不超过正负 0.08 秒。
- 可选的 `touch` 是 `[主旋律起拍, 力度]` 对的数组，同一起拍只能指定一次。主旋律音高、起拍、时值由底稿与音区策略决定。避免同键重击或双手无法覆盖的和弦。

爱乐与舞台版可在 `check --json` 的 `review.wind_handoffs` 中按 `at_s` 回听。比较 `interval` 与 `source_interval`，确认大跳来自原谱还是换乐器时的移八度，再听伴奏是否遮住新主奏。

### 逐音复测

在 `build` 和 `verify` 后用同样的版本选项运行。只读整曲 WAV 和对应工程，无需保留分轨。默认列出相邻主旋律音符的全部交界，`--only wind` 取涉及管乐的换人，`--only extremes` 取多窗口共同标出的位置。可用 `--csv` 将明细送到标准输出，或用 `--json` 同时取得版本和摘要。

```sh
./orchestrate transitions spiral-flow --only wind --json
./orchestrate transitions spiral-flow --style concert-piano --only extremes --json
./orchestrate transitions spiral-flow --style piano-concerto --csv > concerto.csv
# 对照前先制作两边的同一风格
./orchestrate build spiral-v6 --style stage-grand
./orchestrate transitions spiral-flow --style stage-grand --against spiral-v6 --only wind --json
```

| 观察 | 如何回听 |
| --- | --- |
| `time_s`、`bar`、`outgoing`、`incoming` | 按接句起拍定位。向前听完整的来句，再听下一句的走向。用 `interval` 和 `source_interval` 比较实际与底稿的有向半音数。自由改写不推断底稿对应音。 |
| `head_155_dB`、`edge_155_dB` | 前者取后音头减前音头，后者取接入时刻之后减之前。正值表示增强。两种 K 加权电平均用 90、155、220 毫秒窗口复测，短音缩短窗口。摘要 `median_abs_db` 取筛选范围内 155 毫秒差值绝对值的中位数。 |
| `spectrum_distance`、`backing_onsets_65ms` | 前者为两次起音的八频带能量占比距离，范围 0–1。后者统计接入前后各 65 毫秒内的伴奏起拍，不计主线和叠奏。结合混音回听音色变化和声部竞争。 |
| `rest_ms`、`piano_fill_midi`、`backtrack`、`return_interval` | 休止中取靠近旋律的钢琴同拍最高新音。由前一旋律音到过门末音，累计移动减净位移的绝对值即折返半音数。过门末音到下一旋律音单列。没有过门时两项留空。 |
| `piano_above` | 两次旋律起拍之间钢琴伴奏比两端较高音再高出的半音数，含延音下的装饰。没有新钢琴伴奏音时留空。 |

多窗口标记要求同一指标的非零绝对变化在三种窗口下都达到本曲的第 95 百分位。`--against` 取指定工程同一风格的默认版本，沿用无词合唱选项。底稿与主线时间必须对齐。先筛选当前版本，再取对照版的相同位置，旧值在 `prior_` 列，旧版摘要在 `against`。谱面时间不含演奏微偏移。强奏入口与留白可能有意形成反差，调整后应按相同响度回听完整乐句，不追求把所有差值降到最低。
