# -*- coding: utf-8 -*-
"""宣传视频剪辑引擎：只用真实录屏（裁切 / 缩放 / 丢帧提速），PIL 字幕与卡片，按模组选用许可允许商用的背景音乐。

项目内容写在同目录的 video_plan.py（从 skill 的 scripts/video_plan_template.py 复制后修改）：
    OUT_NAME   成片文件名
    SEG        片段列表，见下
    card(kind, path)          画全屏卡片（CARD_xxx 片段），保存为 1920x1080 PNG
    STILLS     {'STILLS_xxx': [(截图名, crop 或 None), ...]}  静帧轮播片段
SEG 每项：(编号, 来源, 起, 止, 提速, ffmpeg 裁切或 None, 标题, 副标题, 标签)
    来源为 素材/录屏/<来源>.mp4；以 CARD_ 开头为卡片（止=时长）；以 STILLS_ 开头为静帧轮播（止=时长）。
规则：只丢帧提速（setpts + fps），不插帧；裁切后最近邻放大（像素画面），整帧 lanczos 缩放。
"""
import json, subprocess, os
from PIL import Image, ImageDraw
from kit import *
import video_plan as plan

REC = W / '素材' / '录屏'
TMP = W / '工程' / '视频中间文件'
OUT = W / '最终视频' / plan.OUT_NAME
music_file = cfg('music.file', '')
if not music_file:
    raise SystemExit('请先按模组题材、氛围和视频节奏选曲，将音频放到 素材/音乐/，并填写 项目配置.json 的 music.file')
MUSIC = W / '素材' / '音乐' / music_file
if not MUSIC.is_file():
    raise SystemExit('配置的背景音乐不存在：%s；请检查 music.file 与 素材/音乐/ 中的文件' % MUSIC)
FF = ffmpeg()
VW, VH, FPS, XF = 1920, 1080, 30, 0.3
KBPS = getattr(plan, 'KBPS', 4200)          # 90 秒以内约 45 MB；时长更长时调低


def run(args):
    r = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-filter_complex_threads','3', '-y'] + args, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)


def caption_png(title, sub, tag, path, gameplay):
    im=Image.new('RGBA',(VW,VH))
    if title:
        top=811 if gameplay else 895
        for t,size,y in ((title,57,top),(sub,40,top+82)):
            glyph=crop_alpha(render_line(t,size,'#fffbef','Black' if size>45 else 'Bold',edge=5,edge_color='#1c121a'))
            im.alpha_composite(glyph,((VW-glyph.width)//2,y))
    im.save(path)


def stills(seg, cap, out, items):
    key, src, a, b = seg[:4]
    part = b / len(items)
    inputs, chains = [], []
    for i, (k, cr) in enumerate(items):
        inputs += ['-loop', '1', '-framerate', str(FPS), '-t', '%.3f' % part, '-i', str(W / '素材' / '截图' / (k + '.png'))]
        c = ('crop=%d:%d:%d:%d,' % tuple(cr)) if cr else ''
        chains.append('[%d:v]%sscale=%d:%d:flags=lanczos,setsar=1,format=yuv420p[p%d]' % (i, c, VW, VH, i))
    concat = ''.join('[p%d]' % i for i in range(len(items))) + 'concat=n=%d:v=1:a=0[base]' % len(items)
    ci = len(items)
    inputs += ['-loop', '1', '-t', '%.3f' % b, '-i', str(cap)]
    fc = ';'.join(chains + [concat, '[%d:v]format=rgba,fade=in:st=0.15:d=0.35:alpha=1,fade=out:st=%.2f:d=0.35:alpha=1[c]' % (ci, b - 0.5),
                            '[base][c]overlay=0:0:format=auto,format=yuv420p[v]'])
    run(inputs + ['-filter_complex', fc, '-map', '[v]', '-c:v', 'libx264', '-crf', '15', '-preset', 'veryfast', '-r', str(FPS), str(out)])


def segment(seg):
    key, src, a, b, speed, crop, title, sub, tag = seg
    out = TMP / (key + '.mp4')
    cap = TMP / (key + '_cap.png')
    caption_png(title, sub, tag, cap, src in ('level','pair'))
    if src.startswith('CARD'):
        card = TMP / (key + '_card.png')
        plan.card(src, card)
        n = int(b * FPS)
        vf = "[0:v]scale=%d:%d,format=yuv420p,zoompan=z='1+0.0004*on':d=%d:s=%dx%d:fps=%d[v]" % (VW, VH, n, VW, VH, FPS)
        run(['-i', str(card), '-filter_complex', vf, '-map', '[v]', '-frames:v', str(n),
             '-c:v', 'libx264', '-crf', '15', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', '-r', str(FPS), str(out)])
        return b
    if src.startswith('STILLS'):
        stills(seg, cap, out, plan.STILLS[src])
        return b
    dur = (b - a) / speed
    c = crop + ',' if crop else ''
    fc = ('[0:v]trim=start=%.3f:end=%.3f,setpts=(PTS-STARTPTS)/%.4f,fps=%d,%sscale=%d:%d:flags=%s,setsar=1,format=yuv420p[base];'
          '[1:v]format=rgba,fade=in:st=0.2:d=0.35:alpha=1,fade=out:st=%.2f:d=0.3:alpha=1[c];'
          '[base][c]overlay=0:0:format=auto,format=yuv420p[v]') % (a, b, speed, FPS, c, VW, VH,
                                                                    'neighbor' if crop else 'lanczos', max(0.6, dur - 0.45))
    run(['-i', str(REC / (src + '.mp4')), '-loop', '1', '-t', '%.3f' % dur, '-i', str(cap), '-filter_complex', fc, '-map', '[v]',
         '-c:v', 'libx264', '-crf', '15', '-preset', 'veryfast', '-r', str(FPS), '-an', str(out)])
    return dur


def main():
    TMP.mkdir(exist_ok=True)
    (W / '最终视频').mkdir(exist_ok=True)
    SEG = plan.SEG
    durs = []
    for seg in SEG:
        durs.append(segment(seg))
        print('segment', seg[0], round(durs[-1], 2), flush=True)
    inputs, fc, offset = [], [], 0.0
    for seg in SEG:
        inputs += ['-i', str(TMP / (seg[0] + '.mp4'))]
    prev = '[0:v]'
    timeline = [dict(key=SEG[0][0], source=SEG[0][1], start=0.0, title=SEG[0][6])]
    for i in range(1, len(SEG)):
        offset += durs[i - 1] - XF
        lab = '[x%d]' % i
        fc.append('%s[%d:v]xfade=transition=fade:duration=%.2f:offset=%.3f%s' % (prev, i, XF, offset, lab))
        prev = lab
        timeline.append(dict(key=SEG[i][0], source=SEG[i][1], start=round(offset, 2), title=SEG[i][6],
                             trim=[SEG[i][2], SEG[i][3]], speed=SEG[i][4], crop=SEG[i][5]))
    total = offset + durs[-1]
    if total > 90:
        raise SystemExit('成片 %.1f 秒，超过 90 秒，请缩短片段或提高提速' % total)
    fc.append('%sformat=yuv420p[v]' % prev)
    fc.append('[%d:a]atrim=0:%.3f,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=1.2,afade=t=out:st=%.3f:d=3,loudnorm=I=-16:TP=-1.5:LRA=11[a]'
              % (len(SEG), total, total - 3))
    inputs += ['-stream_loop', '-1', '-i', str(MUSIC)]
    common = inputs + ['-filter_complex', ';'.join(fc), '-map', '[v]', '-map', '[a]']
    run(common + ['-c:v', 'libx264', '-preset', 'veryfast', '-crf','16', '-maxrate', '%dk' % KBPS, '-bufsize', '8500k',
                  '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-movflags', '+faststart',
                  '-r', str(FPS), str(OUT)])
    info = dict(file=str(OUT.relative_to(W)), duration=round(total, 2), bytes=OUT.stat().st_size, size=[VW, VH], fps=FPS,
                video_kbps_limit=KBPS, music=cfg('music.credit', '') or getattr(plan, 'MUSIC_CREDIT', '') or MUSIC.name,
                music_selection=cfg('music', {}), timeline=timeline,
                rule='trim / crop / scale / speed-up by dropping frames only; no interpolation, no generated imagery')
    (W / '工程' / '视频时间线.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    print('VIDEO', info['duration'], 's', info['bytes'] / 1e6, 'MB')


if __name__ == '__main__':
    main()
