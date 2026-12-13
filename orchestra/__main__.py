"""Command line for project work, style editing, and the original no-project commands."""

import argparse
import csv
import json
import sys
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from .paths import BUILD, BUSES, OUTPUT, PREMASTER, ROOT


def prepare(backend="legacy", download=False):
    from .studio import prepare as load_backend

    load_backend(backend, download)


def region(text):
    start, stop = map(float, text.split(","))
    return start, stop


class CommandParser(argparse.ArgumentParser):
    def error(self, message):
        if "--json" in sys.argv:
            raise ValueError(message)
        super().error(message)


def arguments(argv):
    from .voicing import QUALITIES, SPACES

    parser = CommandParser(
        prog="./orchestrate", description="乐谱、风格与采样制作工具集。支持 --json。"
    )
    commands = parser.add_subparsers(dest="cmd", metavar="command", required=True)

    def add(cmd, help):
        return commands.add_parser(cmd, help=help)

    add("capabilities", "查看工作流、输入和输出")
    for key, help in [
        ("instruments", "乐器、音域与奏法"),
        ("techniques", "可执行配器技法"),
        ("projects", "本地项目和基础音轨"),
    ]:
        add(key, help).add_argument("action", choices=["list"], nargs="?", default="list")
    add("test", "运行离线测试")
    add("album", "按发行曲序核验本地成品，汇总曲名、署名、封面和音频信息").add_argument("project")
    add("all", "兼容命令，完整制作 V2")
    add("mix", "V2 总线混音")
    add("master", "V2 音频母带")
    add("levels", "V2 分段电平")
    add("clean", "清理 V2 中间音频，保留采样及成品")
    add("analyze", "V2 采样诊断")
    add("render", "V2 全部或指定的总线").add_argument("buses", nargs="*")
    add("fetch", "校验与补齐采样").add_argument(
        "--backend", choices=["legacy", "hybrid", "portable"], default="legacy"
    )
    commands.choices["fetch"].add_argument(
        "--grand", action="store_true", help="包括音乐会扩展音源"
    )
    commands.choices["fetch"].add_argument(
        "--salamander", action="store_true", help="校验并补齐三角钢琴"
    )
    ref = add("reference", "本地音频测量")
    ref.add_argument("audio", type=Path)
    ref.add_argument("--region", type=region, metavar="FROM,TO")
    ref.add_argument("--against", type=Path, help="对照本地录音的等响度频谱与动态")
    ref.add_argument("--against-region", type=region, metavar="FROM,TO")
    p = add("styles", "风格发现、录入、试听前检查及发布").add_subparsers(
        dest="action", required=True
    )
    p.add_parser("list")
    for key in ["show", "check", "draft", "publish", "calibrate"]:
        a = p.add_parser(key)
        a.add_argument("name")
        if key == "draft":
            a.add_argument(
                "--from", dest="parent", help="指定基础风格，给出参考音频时默认按示例距离选择"
            )
            a.add_argument("--brief", default="")
            a.add_argument("--reference", type=Path)
            a.add_argument("--region", type=region, metavar="FROM,TO")
            a.add_argument("--set", action="append", default=[], metavar="path=JSON")
        if key == "publish":
            a.add_argument("--review", required=True)
    p = add("new", "用可运行的 16 小节示例创建独立项目")
    p.add_argument("project")
    p.add_argument("--brief", default="")
    p.add_argument("--style", help="显式选择风格，优先于 brief 中的爱乐风格词")
    p.add_argument("--from", dest="source", default="lanterns", help="复用已有项目的曲式与和声")
    p.add_argument("--base", help="复用指定版本的基础音轨")
    p.add_argument("--melody", type=Path, help="替换主旋律，使用单声部 MIDI 或 MusicXML")
    p.add_argument("--track", type=int, default=1, help="轨道或声部，从 1 开始")
    p = add("transcribe", "从分离人声、钢琴或器乐录音导出候选音与转谱草稿，沿用项目时钟与和声")
    p.add_argument("project")
    p.add_argument("audio", type=Path)
    p.add_argument("--mode", choices=["vocal", "piano", "music"], required=True)
    p.add_argument("--offset", type=float, required=True, help="录音中第一拍的秒数")
    p.add_argument("--model", type=Path, help="可选的本地 Basic Pitch ICASSP ONNX 模型")
    p.add_argument("--separate", choices=["cpu", "mps", "cuda"], help="按需用 Demucs 分离混音")
    p.add_argument("--range", dest="limits", nargs=2, type=int, default=[None, None])
    p.add_argument("--base")
    p = add("sheet", "导出并回读校验主旋律，与编曲版 MIDI 分开")
    p.add_argument("project")
    p.add_argument("--base")
    p.add_argument("--format", required=True, choices=["midi", "musicxml"])
    for cmd, help in [
        ("compare", "同一乐句多风格等响度试听"),
        ("check", "检查乐谱并给出分段配器计划"),
        ("build", "制作基础音轨、配器、WAV 和报告"),
        ("base", "保存旋律、和弦、时间轴及钢琴基础音轨"),
        ("migrate", "从同一底稿生成多个版本"),
        ("verify", "验证成品与来源"),
        ("transitions", "按乐谱时间复测已有母带的逐音乐句衔接"),
        ("midi", "独立导出 MIDI"),
        ("mp3", "从成品按需导出 MP3"),
        ("preview", "按段落试听，或用秒数拼接 V2"),
        ("doctor", "检查项目所需的音源及音频工具"),
    ]:
        p = add(cmd, help)
        if cmd == "transitions":
            p.add_argument("--only", choices=["all", "wind", "extremes"], default="all")
            p.add_argument("--against", metavar="PROJECT", help="对照同底稿、同风格的另一项目")
            p.add_argument("--csv", action="store_true", help="仅将逐音明细写到标准输出")
        if cmd == "base":
            p.add_argument(
                "--guides", action="store_true", help="独立输出主线、和声与多声部钢琴缩谱"
            )
        if cmd not in ("base", "migrate", "compare"):
            p.add_argument("--choir", action="store_true", help="使用音乐会风格的无词合唱")
        if cmd == "preview":
            p.add_argument("ranges", nargs="+", metavar="PROJECT|FROM,TO")
            p.add_argument("--section")
        elif cmd in ("verify", "midi", "mp3", "doctor"):
            p.add_argument("project", nargs="?")
        else:
            p.add_argument("project")
        if cmd in ("compare", "preview"):
            if cmd == "compare":
                p.add_argument("--section", required=True)
            p.add_argument("--pickup", type=float, default=0, help="向前包含几拍弱起")
            p.add_argument("--beats", type=float, help="从弱起开始保留几拍")
        p.add_argument("--backend", choices=["portable", "hybrid"])
        if cmd in ("migrate", "compare"):
            p.add_argument("styles", nargs="+", help="风格名列表，或 all")
        elif cmd != "base":
            p.add_argument("--style")
        if cmd != "base":
            p.add_argument("--seed", type=int)
            p.add_argument("--quality", choices=QUALITIES)
            p.add_argument("--space", choices=SPACES)
        p.add_argument("--base", metavar="ID", help="使用已经保存的底稿版本")
    if not argv:
        parser.print_help()
        return
    return parser.parse_args(argv)


def legacy(args):
    from scores.concert import score

    from . import diagnostics, master, meters, midi, mix, render
    from .instruments import group

    s = score()
    cmd = args.cmd
    active = set(map(group, s.events))
    buses = {n: BUSES / f"{n}.npz" for n in meters.names if n in active}
    if cmd in ("all", "doctor", "analyze", "render"):
        prepare(download=cmd == "all")
    if cmd in ("all", "doctor"):
        diagnostics.doctor(s.events)
    if cmd == "analyze":
        diagnostics.analyze(s.events)
    if cmd in ("all", "render"):
        chosen = getattr(args, "buses", [])
        if set(chosen) - set(buses):
            raise ValueError("available buses: " + " ".join(buses))
        render.render(s, chosen)
    if cmd == "levels":
        meters.print_levels(s, buses)
    if cmd in ("all", "mix"):
        mix.mix(s, buses)
    if cmd in ("all", "master", "mp3", "midi"):
        OUTPUT.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=OUTPUT) as scratch:
            d = Path(scratch)
            if cmd == "midi":
                midi.write_midi(d / f"{s.basename}.mid", s)
            elif cmd == "mp3":
                master.export_mp3(d, s, OUTPUT)
            else:
                master.master(d, s, PREMASTER)
            path = next(d.iterdir())
            path.replace(OUTPUT / path.name)
            return dict(file=str(OUTPUT / path.name))
    if cmd == "verify":
        return master.verify_audio(OUTPUT, s)
    if cmd == "preview":
        master.preview(args.ranges, s, OUTPUT, BUILD)
    if cmd == "clean":
        for file in [
            *buses.values(),
            PREMASTER,
            BUILD / "preview.wav",
            BUILD / "preview.mp3",
            BUILD / "sample-analysis.tsv",
        ]:
            file.unlink(missing_ok=True)
    return dict(command=cmd, ok=True)


def style_names(root):
    if not root.exists():
        return []
    return sorted(d.name for d in root.iterdir() if (d / "profile.json").is_file())


def execute(args):
    cmd = args.cmd
    if cmd == "test":
        import unittest

        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        if not result.wasSuccessful() or not result.testsRun:
            raise RuntimeError("test failure")
        return dict(passed=result.testsRun)
    if cmd == "fetch":
        from .samples import fetch, prepare_desks, prepare_piano

        if not args.salamander or args.grand:
            fetch(backend=args.backend)
        if args.salamander:
            prepare_piano(True)
        if args.grand:
            prepare_desks(download=True)
        return dict(backend=args.backend, ok=True)
    from . import projects, studio, styles, voicing
    from .instruments import catalog
    from .techniques import TECHNIQUES

    if cmd == "capabilities":
        return dict(
            schema=1,
            projects="projects/<id>/{song.json,project.json,brief.md}",
            examples=[
                "lanterns",
                "spiral-flow",
                "spiral-v3",
                "spiral-v4",
                "spiral-v5",
                "spiral-v6",
            ],
            concert=styles.CONCERT.split(),
            styles=style_names(styles.STYLES),
            sections=styles.KINDS,
            techniques=sorted(TECHNIQUES),
            backends=["portable", "hybrid"],
            recording=dict(quality=voicing.QUALITIES, space=voicing.SPACES),
            melody=["exact", "octave", "free"],
            default="PCM24 WAV stereo 44100 Hz",
            optional=["MIDI", "MP3", "MusicXML melody"],
            source=[
                "lead sheet",
                "trusted Python arrangement",
                "monophonic MIDI or MusicXML over a template",
            ],
            style_input=["reference", "brief", "explicit"],
            workflow=[
                "transcribe",
                "new",
                "check",
                "preview",
                "base",
                "compare",
                "build",
                "verify",
                "transitions",
                "album",
                "migrate",
                "sheet",
            ],
            guide="AGENTS.md",
        )
    if cmd == "reference":
        from .reference import compare_recordings, measure

        if args.against:
            return compare_recordings(args.audio, args.against, args.region, args.against_region)
        if args.against_region:
            raise ValueError("--against-region requires --against")
        obs = measure(args.audio, *(args.region or ()))
        return dict(**obs, candidates=styles.candidates(obs["measures"]))
    if cmd == "techniques":
        return {k: f.__doc__ for k, f in TECHNIQUES.items()}
    if cmd == "instruments":
        return catalog()
    if cmd == "projects":
        return [
            dict(id=p.name, bases=sorted(d.parent.name for d in p.glob("outputs/base/*/base.json")))
            for p in sorted(projects.PROJECTS.iterdir())
            if (p / "project.json").is_file()
        ]
    if cmd == "album":
        return studio.album(projects.open_project(args.project))
    if cmd == "styles":
        if args.action == "list":
            return dict(styles=style_names(styles.STYLES), drafts=style_names(styles.DRAFTS))
        if args.action == "show":
            return styles.show(args.name)
        if args.action == "calibrate":
            return styles.calibrate(
                style_names(styles.STYLES) if args.name == "all" else [args.name]
            )
        if args.action == "draft":
            return styles.draft(
                args.name, args.parent, args.brief, args.reference, args.region, args.set
            )
        if args.action in ("check", "publish"):
            plan = projects.compile_plan(projects.open_project("lanterns"), args.name)
            if args.action == "publish":
                return styles.publish(args.name, args.review)
            return dict(
                style=args.name,
                example=plan.project.folder.name,
                events=len(plan.score.events),
                sha256=plan.identity,
            )
    if cmd == "new":
        return projects.new(
            args.project,
            args.style or styles.default_for_brief(args.brief),
            args.brief,
            args.source,
            args.base,
            args.melody,
            args.track,
        )
    if cmd == "transcribe":
        from .transcription import analyze

        return analyze(
            projects.open_project(args.project, args.base),
            args.audio,
            args.mode,
            args.offset,
            args.model,
            *args.limits,
            device=args.separate,
        )
    if cmd == "sheet":
        from .exchange import sheet

        return sheet(projects.open_project(args.project, args.base), args.format)
    if cmd == "preview" and args.section:
        if len(args.ranges) != 1:
            raise ValueError("preview PROJECT --section ID")
        args.project = args.ranges[0]
    if not getattr(args, "project", None):
        if getattr(args, "choir", False) or any(
            getattr(args, k, None) is not None
            for k in ("style", "seed", "base", "backend", "quality", "space")
        ):
            raise ValueError("supply a project id")
        return legacy(args)
    p = projects.open_project(args.project, args.base)
    if args.backend:
        p.settings["backend"] = args.backend
    if cmd == "base":
        prepare(p.backend, True)
        if args.guides:
            return studio.guides(p)
        return dict(base=p.base_id, wav=str(studio.base(p)), score=str(p.base_dir / "song.json"))
    recording = {
        key: getattr(args, key) for key in ("quality", "space") if getattr(args, key, None)
    }
    if recording.get("quality") == "classic" and "space" in recording:
        raise ValueError("select light or studio for recording spaces")
    if cmd in ("migrate", "compare"):
        names = (
            style_names(styles.STYLES)
            if args.styles == ["all"]
            else list(dict.fromkeys(args.styles))
        )
        plans = [projects.compile_plan(p, k, args.seed, recording=recording) for k in names]
        studio.prepare(p.backend, True, (e for q in plans for e in q.score.events))
        if cmd == "compare":
            return studio.compare(plans, args.section, args.pickup, args.beats)
        return [studio.build(plan) for plan in plans]
    plan = projects.compile_plan(p, args.style, args.seed, choir=args.choir, recording=recording)
    if cmd == "check":
        return plan.report()
    if cmd == "doctor":
        studio.prepare(p.backend, False, plan.score.events)
        studio.inspect_score(plan.score, download=False)
        studio.diagnostics.doctor(p.base().events)
        return dict(backend=p.backend, ok=True)
    if cmd == "build":
        studio.prepare(p.backend, True, plan.score.events)
        return studio.build(plan)
    if cmd == "verify":
        return studio.verify(plan)
    if cmd == "transitions":
        from .transitions import review

        other = None
        if args.against:
            other = projects.compile_plan(
                projects.open_project(args.against), plan.profile["id"], choir=args.choir
            )
        return review(plan, args.only, other)
    if cmd == "preview":
        return studio.preview(plan, args.section, args.pickup, args.beats)
    if cmd in ("midi", "mp3"):
        return studio.export(plan, cmd)
    raise RuntimeError(cmd)


def cli():
    raw = sys.argv[1:]
    machine = "--json" in raw
    args = arguments([x for x in raw if x != "--json"])
    if not args:
        return
    if getattr(args, "csv", False):
        if machine:
            raise ValueError("choose either --csv or --json")
        rows = execute(args)["rows"]
        if rows:
            writer = csv.DictWriter(sys.stdout, rows[0].keys())
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        k: " ".join(map(str, v))
                        if isinstance(v, list)
                        else int(v)
                        if isinstance(v, bool)
                        else v
                        for k, v in row.items()
                    }
                )
        return
    if machine:
        with redirect_stdout(StringIO()):
            result = execute(args)
    else:
        result = execute(args)
    print(json.dumps(result, ensure_ascii=False, indent=None if machine else 2, allow_nan=False))


if __name__ == "__main__":
    try:
        cli()
    except (
        OSError,
        ValueError,
        RuntimeError,
        EOFError,
        TypeError,
        AttributeError,
        KeyError,
    ) as exc:
        if "--json" in sys.argv:
            print(json.dumps({"error": str(exc), "type": type(exc).__name__}, ensure_ascii=False))
        else:
            print(f"orchestrate: {exc}", file=sys.stderr)
        raise SystemExit(1)
