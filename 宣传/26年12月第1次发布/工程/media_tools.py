# -*- coding: utf-8 -*-
"""素材整理工具（宿主机 Python 3，放在 工程/ 下运行）。

python media_tools.py sheet <输出.png> <截图名...>          截图拼成 4 列检查图（缩到 640x360）
python media_tools.py vsheet <录屏名> <起秒> <时长> <输出.png> [fps] [crop]   录屏抽帧拼图，找特效最完整的一帧
python media_tools.py frame <录屏名> <秒> <游戏画面名>       从录屏抽一整帧到 素材/游戏画面/（真实画面，只解码不处理）
python media_tools.py archive                                录屏归档成 1280x720（原片哈希写进同名 json 的 original 字段）
python media_tools.py prune                                  删掉没被任何成图（工程/报告/*.json）引用的截图与游戏画面；
                                                             视频静帧在 video_plan.STILLS 里，会自动保留
"""
import sys, os, json, glob, hashlib, subprocess
from kit import W, ffmpeg
from PIL import Image

FF = ffmpeg()
REC = W / '素材' / '录屏'


def sha(p):
    return hashlib.sha256(open(p, 'rb').read()).hexdigest()


def run(args):
    r = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y'] + args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)


def sheet(out, keys, cols=4):
    ims = []
    for k in keys:
        p = W / '素材' / '截图' / (k + '.png')
        if not p.exists():
            p = W / '素材' / '游戏画面' / (k + '.png')
        ims.append(Image.open(p).convert('RGB').resize((640, 360)))
    o = Image.new('RGB', (640 * cols, 360 * ((len(ims) + cols - 1) // cols)))
    for i, im in enumerate(ims):
        o.paste(im, ((i % cols) * 640, (i // cols) * 360))
    o.save(out)


def vsheet(key, start, dur, out, fps='10', crop=None):
    vf = 'fps=%s,%sscale=640:-1,tile=4x3' % (fps, (crop + ',') if crop else '')
    run(['-ss', str(start), '-t', str(dur), '-i', str(REC / (key + '.mp4')), '-vf', vf, '-frames:v', '1', out])


def frame(key, t, name):
    (W / '素材' / '游戏画面').mkdir(exist_ok=True)
    run(['-ss', str(t), '-i', str(REC / (key + '.mp4')), '-frames:v', '1', str(W / '素材' / '游戏画面' / (name + '.png'))])


def archive():
    for mp4 in sorted(REC.glob('*.mp4')):
        meta = mp4.with_suffix('.json')
        j = json.loads(meta.read_text(encoding='utf-8')) if meta.exists() else {}
        if j.get('archive'):
            continue
        tmp = mp4.with_name('_a_' + mp4.name)
        run(['-i', str(mp4), '-vf', 'scale=1280:720:flags=lanczos', '-c:v', 'libx264', '-preset', 'slow', '-crf', '25',
             '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', str(tmp)])
        res = (j.get('crop') or [0, 0, 0, 0])[2:] or None
        j['original'] = dict(resolution=res, sha256=sha(mp4), bytes=mp4.stat().st_size)
        os.replace(tmp, mp4)
        j['archive'] = dict(resolution=[1280, 720], sha256=sha(mp4), bytes=mp4.stat().st_size, encoder='libx264 crf25, lanczos downscale only')
        meta.write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding='utf-8')
        print(mp4.name, j['original']['bytes'] // 10 ** 6, '->', j['archive']['bytes'] // 10 ** 6, 'MB')


def prune():
    used = set()
    for f in glob.glob(str(W / '工程' / '报告' / '*.json')):
        for s in json.load(open(f, encoding='utf-8')).get('sources', []):
            used.add(os.path.normpath(str(W / s['file'])))
    try:
        import video_plan
        for items in getattr(video_plan, 'STILLS', {}).values():
            for k, _ in items:
                used.add(os.path.normpath(str(W / '素材' / '截图' / (k + '.png'))))
    except ImportError:
        pass
    allf = set(os.path.normpath(p) for p in glob.glob(str(W / '素材' / '截图' / '*.png')) + glob.glob(str(W / '素材' / '游戏画面' / '*.png')))
    unused = sorted(allf - used)
    for p in unused:
        os.remove(p)
    print('保留', len(allf & used), '删除', len(unused))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'sheet':
        sheet(sys.argv[2], sys.argv[3:])
    elif cmd == 'vsheet':
        vsheet(*sys.argv[2:])
    elif cmd == 'frame':
        frame(sys.argv[2], sys.argv[3], sys.argv[4])
    elif cmd == 'archive':
        archive()
    elif cmd == 'prune':
        prune()
