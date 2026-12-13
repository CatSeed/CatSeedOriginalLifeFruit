# -*- coding: utf-8 -*-
"""检查尺寸、数量、文案字数和视频规格，写出真实采集记录与成图总览。

尺寸规范见 FIXED（按平台要求改）。采集环境写在 工程/采集信息.json，例如：
{"client": "NetEase Minecraft 3.10.0.448891 (Minecraft 1.21.130)", "world": "XXX开发测试 (单人, Windows)",
 "mod": "XXX 1.2.0 (提交 abc1234)", "capture": "Windows Graphics Capture, 2560x1440, 30fps frame selection"}
"""
import json, hashlib, subprocess, os, re
from pathlib import Path
from PIL import Image
from kit import W, sha, C, ffmpeg

FF = ffmpeg()
img = W / '最终图片'
problems, report = [], {}

details = sorted(img.glob('详情*.png'))
report['详情图'] = []
for p in details:
    w, h = Image.open(p).size
    report['详情图'].append([p.name, w, h])
    if w != 1000 or not (0 < h <= 4000):
        problems.append('详情图尺寸不符: %s %dx%d' % (p.name, w, h))
if not 1 <= len(details) <= 10:
    problems.append('详情图数量 %d' % len(details))

FIXED = fixed = {'轮播01': (992, 558), '轮播02': (992, 558), '轮播03': (992, 558), 'ICON_1000x1000': (1000, 1000),
         'POS_900x580': (900, 580), 'banner_迭代ICON_992x558': (992, 558), '资源中心首页轮播_940x450': (940, 450),
         '视频封面_992x558': (992, 558), '反馈群与B站': (1000, None)}
report['其他图片'] = []
for prefix, size in fixed.items():
    hits = [p for p in img.glob(prefix + '*.png')]
    if len(hits) != 1:
        problems.append('缺少或重复: %s' % prefix); continue
    s = Image.open(hits[0]).size
    report['其他图片'].append([hits[0].name, *s])
    if size[1] is None and s[0] == size[0]:      # 只规定宽度
        continue
    if s != size:
        problems.append('尺寸不符: %s %s' % (hits[0].name, s))

psd = W / '分层PSD'
for p in img.glob('*.png'):
    if not (psd / (p.stem + '.psd')).exists():
        problems.append('缺少分层PSD: ' + p.stem)

texts = {}
for p in (W / '文案').glob('*.txt'):
    t = p.read_text(encoding='utf-8')
    texts[p.name] = dict(chars=len(t.strip()), chars_no_space=len(''.join(t.split())))
report['文案'] = texts
for name, limit in (('详情介绍_900字以内.txt', 900), ('更新纪要_200字以内.txt', 200)):
    if name not in texts:
        problems.append('缺少文案: %s' % name)
    elif texts[name]['chars'] > limit:
        problems.append('%s 超过 %d 字（%d）' % (name, limit, texts[name]['chars']))

videos = list((W / '最终视频').glob('*.mp4'))
report['视频'] = []
for v in videos:
    r = subprocess.run([FF, '-hide_banner', '-i', str(v)], capture_output=True, text=True, encoding='utf-8', errors='replace')
    m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', r.stderr)
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    vs = re.search(r'Video: .*? (\d{3,4})x(\d{3,4}).*? ([\d.]+) fps', r.stderr)
    has_audio = 'Audio:' in r.stderr
    dec = subprocess.run([FF, '-hide_banner', '-v', 'error', '-i', str(v), '-f', 'null', '-'], capture_output=True, text=True)
    item = dict(file=v.name, seconds=round(dur, 2), mb=round(v.stat().st_size / 1e6, 2), size=[int(vs.group(1)), int(vs.group(2))],
                fps=float(vs.group(3)), audio=has_audio, decode_errors=dec.stderr.strip()[:300])
    report['视频'].append(item)
    if dur > 90 or v.stat().st_size > 50e6 or not has_audio or dec.stderr.strip() or item['fps'] < 30:
        problems.append('视频不符合要求: %s' % item)

# capture records
info_path = W / '工程' / '采集信息.json'
rec = json.loads(info_path.read_text(encoding='utf-8')) if info_path.exists() else {}
if not rec:
    problems.append('缺少 工程/采集信息.json（客户端版本、测试档、模组版本、采集方式）')
rec.update({'screenshots': {}, 'gameplay_stills': {}, 'recordings': {}})
for p in sorted((W / '素材' / '截图').glob('*.png')):
    rec['screenshots'][p.name] = sha(p)
for p in sorted((W / '素材' / '游戏画面').glob('*.png')):
    rec['gameplay_stills'][p.name] = sha(p)
for p in sorted((W / '素材' / '录屏').glob('*.mp4')):
    meta = p.with_suffix('.json')
    m = json.loads(meta.read_text(encoding='utf-8')) if meta.exists() else {}
    rec['recordings'][p.name] = dict(sha256=sha(p), frames=m.get('frames'), capture_average_fps=m.get('capture_average_fps'),
                                     max_frame_gap=m.get('max_frame_gap'), drops=m.get('drops'), duplicates_inserted=m.get('duplicates_inserted'),
                                     original=m.get('original'), archive=m.get('archive'))
(W / '来源' / '真实采集记录.json').write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding='utf-8')

# 项目预览。先展示封面和横版，再按顺序排四张详情图。
from kit import PSDImage, ImageChops
for p in img.glob('*.png'):
    doc=PSDImage.open(psd / (p.stem+'.psd'))
    base=Image.open(p).convert('RGB')
    if base.size!=doc.size or ImageChops.difference(base,doc.topil().convert('RGB')).getbbox():
        problems.append('PSD 合并图不一致 '+p.name)
if len(videos)!=1:
    problems.append('成片数量应为一部')
sheet=Image.new('RGB',(1820,1896),C['bg1'])
def place(p,x,y,w):
    im=Image.open(p).convert('RGB')
    thumb=im.resize((w,round(w*im.height/im.width)),Image.Resampling.LANCZOS)
    sheet.paste(thumb,(x,y))
    return y+thumb.height+16
def other(prefix):
    return next(img.glob(prefix+'*.png'))
place(other('ICON_'),20,20,434)
for j,pair in enumerate([('banner_','轮播01'),('视频封面','轮播02'),('资源中心首页','轮播03')]):
    x=468+448*j
    place(other(pair[0]),x,20,434)
    place(other(pair[1]),x,281,434)
place(other('POS_'),20,470,434)
place(other('反馈群'),495,540,378)
for j,name in enumerate(['ready','success']):
    im=Image.open(W/'素材'/'截图'/(name+'.png')).crop((700,305,1860,1080)).convert('RGB')
    sheet.paste(im.resize((414,277),Image.Resampling.LANCZOS),(926+j*448,540))
for j,p in enumerate(details):
    place(p,20+448*j,843,434)
sheet.save(W / '工程' / '成图总览.png', optimize=True)

report['问题'] = problems
(W / '工程' / '交付检查.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False, indent=1))
