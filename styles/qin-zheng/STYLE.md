# 琴筝和鸣 · Qin & Zheng

古风音乐会的双主奏编配。古琴的中低音先把旋律唱清，古筝在句间回答。第一次副歌就打开高低音区，重现时换一条伴奏线，终段保留最宽的音域。允许同类乐器叠录。按原调性、和弦与速度演奏，移八度时仍保留弱起、音级和时值。

| 乐段 | 听辨重点 |
| --- | --- |
| 引子与主歌 | 交错拨弦和泛音。主奏随乐句换手，另一件乐器在歌声的空隙里回应。 |
| 过渡与副歌 | 先收短低音，古筝从弱起进入。摇指支撑长音，古琴落在重拍。重复段改用反向行进的内声。 |
| 桥段与弱奏 | 两件乐器先后模仿，随后留下古琴的按滑、吟揉和休止。 |
| 终段与收束 | 用刮奏引出高低八度。回到开头的交错节奏，让终止和弦和高音泛音自然消散。 |

用 `./orchestrate build spiral-v6 --style qin-zheng` 制作全曲。对照[《spiral》](../../projects/spiral-v6/brief.md)的第一次副歌、弱奏和终段，再听[《灯舟》](../../projects/lanterns/brief.md)的 6/8 拍。按曲目调整 `mix.gains.guqin` 和 `mix.gains.guzheng` 可平衡琴身和高音。底稿与节拍由原项目控制。

## 录音来源与局限

- [Guqin-open-strings.wav，RafaelCaro](https://freesound.org/people/RafaelCaro/sounds/176266/) 按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名使用。
- [LOVELY CHINESE GUZHENG PLUCKED.wav，Pufermufin](https://freesound.org/people/Pufermufin/sounds/396868/) 采用 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)。

两份录音均取自 Freesound 公开的高质量 MP3 预览，经过单音切分、滤波、调音、叠录与共鸣模拟。署名和修改说明随导出的音频保留。再次分发时请一并保留来源与许可。演奏中的按滑、泛音、摇指与止音由采样和模型模拟。虚拟音域及叠奏不代表两位演奏者能在传统定弦下直接演出。MIDI 仅保留分轨缩谱，音色以 WAV 为准。

## 乐句与织体

同一乐句优先保留连续音区。短音与快速同音以清晰拨弦为主，按滑留给有时值的上行音。摇指减少重复触弦的音高波动，换和弦时先收掉不在新和弦内的伴奏音。

light 和 studio 保留古筝的立体声，摇指交替使用实录拨弦。古琴用录音的整周期交叠延长短弦声。原始素材仍只有七个古琴散音，按音与高音区需要重点听辨。
