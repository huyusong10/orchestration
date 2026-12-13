# spiral · 三首专辑定稿

后续制作从本项目接续。[V6](../spiral-v6/brief.md) 保留作对照。两版共用底稿，保留 122 BPM、4/4、降 E 大调、弱起、再现和尾声。沿用 studio 音源和 airy 空间，明亮、通透，留下长音的空间。三首均为纯器乐，未混入原唱录音。

## 制作与回听

```sh
./orchestrate migrate spiral-flow stage-grand concert-piano piano-concerto
./orchestrate album spiral-flow --json
./orchestrate transitions spiral-flow --only wind --json
./orchestrate transitions spiral-flow --style concert-piano --json
./orchestrate transitions spiral-flow --style piano-concerto --json
```

按[逐音复测](../../README.md#逐音复测)对齐母带。若已制作同一风格的 V6，附加 `--against spiral-v6` 比较。先看乐谱与声部，再对照同响度的完整乐句。

- 交响版保留钢琴、双竖琴引子和大编制。1:01 弦乐进入时伴奏让开。1:23 单簧管下行。2:10 小号长音交给弦乐同音渐强。2:57 至 3:01 钢琴经长笛转独奏小提琴，3:07 主动展开强奏。
- 两首钢琴版共用乐句谱。约 0:24 从 G、F、降 E、C 下行到降 B，再引回旋律。1:14 用内声承接衰减的长音。1:43 重复的降 B 之间用 F、降 E、C 下行，3:31 保留尾声的高音回转。
- 两次主歌约 0:21 和 1:30，独奏由钢琴内声回答。协奏给独奏弦乐留出位置，避免同拍重复强调。

## 上传资料

按 [project.json](project.json) 的专辑顺序取 `album` 结果中的公开曲名。歌手栏沿用已绑定的 `ASTRAL PHILHARMONIC`，编配与演奏署名星界爱乐乐团 Astral Philharmonic。保留文件内的双语艺名、封面和乐团备注。工程文件名、方案字母、版本号和平台误识别出来的前后缀不进入曲名。

原作选 [LONGMAN《spiral》日语完整版](https://www.sonymusic.co.jp/artist/longman/discography/AICL-4413)。[官方词曲署名](https://www.youtube.com/watch?v=fE9trKOuT3Q)为 HIROYA HIRAI。已定稿的文件将作者和乐队合写在作曲标签中，填表时把原唱 LONGMAN 和词曲作者分开。对包含翻弹的分类，三首均选翻唱、录音室、纯音乐。无演唱歌词。平台有 AI 创作声明时如实标明 AI 辅助编配及虚拟乐器制作。

| 曲序 | 版本 | 可选别名 | 曲风建议 | 情绪建议 |
| --- | --- | --- | --- | --- |
| 01 | 交响 | 无职转生Ⅱ 片头曲（交响乐版） | 古典、交响乐、管弦乐 | 激昂、感动、希望 |
| 02 | 钢琴独奏 | 无职转生Ⅱ 片头曲（钢琴独奏版） | 古典、钢琴、轻音乐 | 安静、治愈、空灵 |
| 03 | 钢琴协奏 | 无职转生Ⅱ 片头曲（钢琴协奏版） | 古典、协奏曲、钢琴 | 温暖、浪漫、感动 |

别名、标签和 EP 分类按平台可选项填写。把每曲 `metadata.credits` 中的采样作者、来源、许可链接及修改说明保留在制作人员或简介栏。发布前单独确认改编和传播授权，不从本地核验结果推断版权状态。

### 专辑简介

同一段旋律，三种不同的相遇。

星界爱乐乐团以交响乐、钢琴独奏与钢琴协奏三种形式，重新演绎 LONGMAN 为动画《无职转生Ⅱ》创作的片头曲《spiral》。

双竖琴缓缓展开序章，木管、铜管与弦乐接力唱出旋律。第二次相遇，只留一架钢琴。最后，弦乐在琴声停顿的地方轻轻答话。

愿每一次回到起点，都能比从前走得更远。
