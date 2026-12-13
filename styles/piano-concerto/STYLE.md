# 钢琴协奏 · Piano Concerto

钢琴始终唱主旋律。弦乐在钢琴的长音、休止和弱起之间接句。与[独奏](../concert-piano/STYLE.md)共用键盘写法和底稿，小提琴回应时钢琴右手收起一部分高音装饰。

| 段落 | 听辨重点 |
| --- | --- |
| 引子与主歌 | 先听清钢琴的低音和触键，再让独奏大提琴接句。主歌再现时让出空间给小提琴。 |
| 推进与副歌 | 弦乐随钢琴的分解和弦上行，第一次高潮前收束。大提琴给出低声部答句，小提琴在下一句弱起时接过来。再现时扩大弦乐音域。 |
| 桥段与弱奏 | 钢琴低音句与小提琴对答，高音句由大提琴接续。弦乐在弱奏的第一声之前退出。 |
| 终段与收尾 | 两组小提琴、中提琴、大提琴和低音提琴与钢琴合流。低音提琴只在副歌和终段落重音。最后和弦由钢琴独自收束。 |

用 `./orchestrate build spiral-flow --style piano-concerto` 和 `./orchestrate verify spiral-flow --style piano-concerto` 制作与核对[《spiral》](../../projects/spiral-flow/brief.md)。用 `./orchestrate compare lanterns concert-piano piano-concerto --section lights --pickup 1.5` 对照 6/8 拍的弱起与声部衔接。

听平衡时先确认低音八度、内声与主旋律是否仍然清楚。调整弦乐用 `mix.gains.strings`、`cello` 与 `bass` 三条总线，音量单位为 dB。此风格仅使用钢琴与弦乐，保留双手跨度与同键释放约束。

共用独奏的推进段脉动和作品乐句谱。独奏中由内声承担的回答，在协奏中可以留给弦乐。先听单独的钢琴，再听弦乐进入后的同一乐句，避免换句时重复强调同一个上行音型。
