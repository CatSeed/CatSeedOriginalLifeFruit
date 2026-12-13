# -*- coding: utf-8 -*-
"""宣传物料排版工具（开发机 Python 3，不是游戏脚本）。

用法：把本 skill 的 scripts/ 下 kit.py、psd_tools/、edit_video.py、check_deliverables.py
复制到 <发布目录>/工程/，项目自己的 compose_*.py 也放在 工程/ 里，`from kit import *`。

- W 为发布目录（工程/ 的上一级），素材一律从 W/素材/ 读取。
- 真实截图只做裁切和等比缩放；像素贴图只做最近邻整数放大（px）。
- 文字用 Noto Sans SC（OFL）在目标尺寸直接排版。
- Art.save() 同时输出 PNG、分层 PSD（回读逐像素校验）和 工程/报告/<名称>.json。
- 项目信息全部来自 工程/项目配置.json（CFG）：模组名、标题、卖点、作者、反馈渠道、更新年月、配色……
  脚本里不写死任何模组名、日期、群号。CFG 缺项时给出明确报错。
- 配色 C 先取默认，再用 CFG['theme'] 覆盖。
"""
from pathlib import Path
from functools import lru_cache
import sys, json, hashlib, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W = Path(__file__).resolve().parents[1]          # 发布目录：<项目>/宣传/<YY年MM月第N次发布>/
ROOT = W.parents[1]                               # 项目根目录
sys.path.insert(0, str(Path(__file__).resolve().parent))
from psd_tools import PSDImage
from psd_tools.constants import Compression

NEAR = Image.Resampling.NEAREST
LANCZOS = Image.Resampling.LANCZOS
FONT = os.environ.get('PROMO_FONT', 'C:/Windows/Fonts/NotoSansSC-VF.ttf')

# 默认配色：深色底 + 主题强调色。项目配色写在 项目配置.json 的 theme 里
C = dict(bg0='#171a24', bg1='#0e1016', panel='#1b1f2c', panel2='#232838', line='#3b4260',
         red='#ff6b6b', red2='#e8484f', gold='#ffc75a', gold2='#f4a93a', cyan='#5fe0ee',
         white='#f5f2ee', muted='#b7b3c2', dim='#7c7890', dark='#0b0c11', green='#7ee06a')

CFG_PATH = W / '工程' / '项目配置.json'
CFG = json.loads(CFG_PATH.read_text(encoding='utf-8')) if CFG_PATH.exists() else {}
C.update(CFG.get('theme') or {})


def cfg(path, default=KeyError):
    """按 'mod.name' 这样的路径取配置；没有默认值时缺项直接报错，提示去填 项目配置.json。"""
    cur = CFG
    for key in path.split('.'):
        if isinstance(cur, dict) and key in cur and cur[key] not in (None, ''):
            cur = cur[key]
        elif default is KeyError:
            raise SystemExit('项目配置.json 缺少 %s（%s）' % (path, CFG_PATH))
        else:
            return default
    return cur


def update_label():
    """“YYYY年M月更新”，来自 release.year / release.month（new_release.py 按当天日期写入）。"""
    return cfg('release.label', None) or '%d年%d月更新' % (cfg('release.year'), cfg('release.month'))


def mod_title_lines():
    """标题分两行显示时的两段，例如 ["横扫", "攻击"]；没配置就按字数对半分。"""
    lines = cfg('mod.title_lines', None)
    if lines:
        return lines
    name = cfg('mod.name')
    half = (len(name) + 1) // 2
    return [name[:half], name[half:]] if len(name) >= 4 else [name]

BG, PANELS, SHOTS, ASSETS, TEXT, BRAND = ('01 背景与原版材质', '02 分区面板与边框', '03 真实游戏截图',
                                         '04 模组贴图与原版物品', '05 独立文字图层', '06 品牌元素')
GROUPS = [BG, PANELS, SHOTS, ASSETS, TEXT, BRAND]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def asset(rel):
    return Image.open(W / '素材' / rel).convert('RGBA')


@lru_cache(None)
def font(size, weight='Bold'):
    f = ImageFont.truetype(FONT, size)
    f.set_variation_by_name(weight)
    return f


def text_width(s, size, weight='Bold'):
    return font(size, weight).getlength(s)


def render_line(s, size, color, weight='Bold', shadow=None, edge=0, edge_color='#000000'):
    """单行文字，按字体行高裁切。shadow：偏移投影色；edge：描边宽度。"""
    f = font(size, weight)
    asc, desc = f.getmetrics()
    pad = edge + (6 if shadow else 0)
    w = max(1, int(round(f.getlength(s))) + 4 + pad * 2)
    h = asc + desc + pad * 2
    im = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(im)
    if shadow:
        sh = Image.new('RGBA', (w, h))
        ImageDraw.Draw(sh).text((pad + 3, pad + 4), s, font=f, fill=shadow, stroke_width=edge, stroke_fill=shadow)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(2)))
        d = ImageDraw.Draw(im)
    d.text((pad, pad), s, font=f, fill=color, stroke_width=edge, stroke_fill=edge_color)
    return im


def rich_line(parts, size, weight='Bold'):
    """parts: [(文字, 颜色[, 字重])]，同一基线。"""
    f0 = font(size, weight)
    asc, desc = f0.getmetrics()
    total = sum(font(size, p[2] if len(p) > 2 else weight).getlength(p[0]) for p in parts)
    im = Image.new('RGBA', (int(total) + 4, asc + desc))
    d = ImageDraw.Draw(im)
    x = 0
    for p in parts:
        f = font(size, p[2] if len(p) > 2 else weight)
        d.text((x, 0), p[0], font=f, fill=p[1])
        x += f.getlength(p[0])
    return im


NO_LINE_START = set(u'，。、：；！？）》」』”’·…%')
NO_LINE_END = set(u'“‘（《「『')


def _tail_word(cur):
    j = len(cur)
    while j > 0 and cur[j - 1].isascii() and (cur[j - 1].isalnum() or cur[j - 1] in '.+-'):
        j -= 1
    return j


def wrap(s, size, maxw, weight='Regular'):
    """中文按字换行：标点不落行首、开引号不落行尾、英文单词和数字不拆开。"""
    lines, cur = [], u''
    for ch in s:
        if ch == '\n':
            lines.append(cur); cur = u''; continue
        if text_width(cur + ch, size, weight) > maxw and cur:
            if ch in NO_LINE_START and len(cur) > 1:
                j = _tail_word(cur)
                j = j if 0 < j < len(cur) else len(cur) - 1
                while j > 1 and cur[j - 1] in NO_LINE_END:
                    j -= 1
                lines.append(cur[:j]); cur = cur[j:] + ch; continue
            if ch.isascii() and ch.isalnum():
                j = _tail_word(cur)
                if 0 < j < len(cur):
                    while j > 1 and cur[j - 1] in NO_LINE_END:
                        j -= 1
                    lines.append(cur[:j]); cur = cur[j:] + ch; continue
            j = len(cur)
            while j > 1 and cur[j - 1] in NO_LINE_END:
                j -= 1
            lines.append(cur[:j]); cur = cur[j:] + ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return [ln.lstrip(' ') for ln in lines]     # 折行处的空格不留在行首


def px(im, scale):
    """像素贴图整数倍最近邻放大。"""
    return im.resize((im.width * scale, im.height * scale), NEAR)


def tile(rel, w, h, scale=4, alpha=255):
    im = px(asset(rel), scale)
    out = Image.new('RGBA', (w, h))
    for y in range(0, h, im.height):
        for x in range(0, w, im.width):
            out.alpha_composite(im, (x, y))
    if alpha < 255:
        out.putalpha(out.getchannel('A').point(lambda a: a * alpha // 255))
    return out


def vgrad(w, h, top, bottom):
    a = Image.new('RGBA', (1, 2))
    a.putpixel((0, 0), Image.new('RGBA', (1, 1), top).getpixel((0, 0)))
    a.putpixel((0, 1), Image.new('RGBA', (1, 1), bottom).getpixel((0, 0)))
    return a.resize((w, h), Image.Resampling.BILINEAR)


def hgrad(w, h, left, right):
    return vgrad(h, w, left, right).transpose(Image.Transpose.ROTATE_270).transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def radial(w, h, cx, cy, rx, ry, color, strength):
    import numpy as np
    y, x = np.mgrid[:h, :w]
    g = np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2))
    rgb = Image.new('RGB', (1, 1), color).getpixel((0, 0))
    arr = np.zeros((h, w, 4), dtype='uint8')
    arr[..., 0], arr[..., 1], arr[..., 2] = rgb
    arr[..., 3] = (g * 255 * strength).clip(0, 255).astype('uint8')
    return Image.fromarray(arr, 'RGBA')


def panel(w, h, fill=None, line=None, accent=None, accent_h=4, rivets=False):
    """程序画的纯色面板：2px 描边。顶部强调条（accent）和四角铆钉（rivets）是常见模板套路，默认关闭；
    能用原版界面贴图时优先 nineslice()，见 references/排版设计.md「去模板味」。"""
    im = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), fill=fill or C['panel'], outline=line or C['line'], width=2)
    if accent:
        d.rectangle((0, 0, w - 1, accent_h - 1), fill=accent)
    if rivets:
        top = 8 + (accent_h if accent else 0)
        for x, y in ((8, top), (w - 14, top), (8, h - 14), (w - 14, h - 14)):
            d.rectangle((x, y, x + 5, y + 5), fill='#0c0d13')
            d.point((x, y), fill='#5a6286')
    return im


# Minecraft 文字格式代码 §0~§f 的原版颜色。浅色纸面上可读的是 §0 §1 §2 §4 §5 §8 等深色。
MC_COLORS = {'0': '#000000', '1': '#0000aa', '2': '#00aa00', '3': '#00aaaa', '4': '#aa0000', '5': '#aa00aa',
             '6': '#ffaa00', '7': '#aaaaaa', '8': '#555555', '9': '#5555ff', 'a': '#55ff55', 'b': '#55ffff',
             'c': '#ff5555', 'd': '#ff55ff', 'e': '#ffff55', 'f': '#ffffff'}


def nineslice(rel, w, h, scale=4, slices=None):
    """按原版 UI 九宫格放大界面贴图（书页、对话框等），得到 w×h 的面板。
    slices 缺省时读取同名 .json 的 nineslice_size（整数或 [左, 上, 右, 下]）；
    四角做整数倍最近邻放大，边和中心拉伸切线上的像素，与游戏内渲染一致。"""
    src = asset(rel)
    if slices is None:
        meta = (W / '素材' / rel).with_suffix('.json')
        if not meta.exists():
            raise FileNotFoundError('缺少九宫格配置 %s：从原版 textures/ui 一并复制同名 json，或传入 slices。' % meta)
        slices = json.loads(meta.read_text(encoding='utf-8'))['nineslice_size']
    l, t, r, b = (slices,) * 4 if isinstance(slices, int) else slices
    sw, sh = src.size
    # 源图中间没有像素时（如 book_frame 42px、切线 21），取切线右 / 下侧的一列 / 一行拉伸
    cx0, cx1 = l, max(sw - r, l + 1)
    cy0, cy1 = t, max(sh - b, t + 1)
    L, T, R, B = l * scale, t * scale, r * scale, b * scale
    cw, ch = w - L - R, h - T - B
    assert cw >= 0 and ch >= 0, ('九宫格面板太小', rel, w, h)
    out = Image.new('RGBA', (w, h))

    def put(box, size, xy):
        if size[0] > 0 and size[1] > 0:
            out.alpha_composite(src.crop(box).resize(size, NEAR), xy)

    put((0, 0, l, t), (L, T), (0, 0))
    put((sw - r, 0, sw, t), (R, T), (w - R, 0))
    put((0, sh - b, l, sh), (L, B), (0, h - B))
    put((sw - r, sh - b, sw, sh), (R, B), (w - R, h - B))
    put((cx0, 0, cx1, t), (cw, T), (L, 0))
    put((cx0, sh - b, cx1, sh), (cw, B), (L, h - B))
    put((0, cy0, l, cy1), (L, ch), (0, T))
    put((sw - r, cy0, sw, cy1), (R, ch), (w - R, T))
    put((cx0, cy0, cx1, cy1), (cw, ch), (L, T))
    return out


def mc_slot(w, h, k=3, base=(139, 139, 139), dark=(55, 55, 55), light=(255, 255, 255)):
    """原版物品格样式：左上暗、右下亮的 k 像素斜面。"""
    im = Image.new('RGBA', (w, h), base + (255,))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, k - 1), fill=dark)
    d.rectangle((0, 0, k - 1, h - 1), fill=dark)
    d.rectangle((0, h - k, w - 1, h - 1), fill=light)
    d.rectangle((w - k, 0, w - 1, h - 1), fill=light)
    d.rectangle((w - k, 0, w - 1, k - 1), fill=base)
    d.rectangle((0, h - k, k - 1, h - 1), fill=base)
    return im


def shadow(w, h, radius=14, opacity=120, spread=0):
    pad = radius * 3
    im = Image.new('RGBA', (w + pad * 2, h + pad * 2))
    ImageDraw.Draw(im).rectangle((pad - spread, pad - spread, pad + w + spread, pad + h + spread), fill=(0, 0, 0, opacity))
    return im.filter(ImageFilter.GaussianBlur(radius)), pad


def pill(text, size, fg, bg, padx=12, pady=5, weight='Black'):
    t = render_line(text, size, fg, weight)
    im = Image.new('RGBA', (t.width + padx * 2, t.height + pady * 2))
    ImageDraw.Draw(im).rectangle((0, 0, im.width - 1, im.height - 1), fill=bg)
    im.alpha_composite(t, (padx, pady))
    return im


# ---------------------------------------------------------------- 序列帧
def strip_frame(rel, i, fw, fh=None):
    """横排序列帧取第 i 帧（例如 8 帧 32x32 的横扫、6 帧击打特效）。"""
    im = asset(rel)
    fh = fh or im.height
    return im.crop((i * fw, 0, i * fw + fw, fh))


def fullest_frame(rel, fw, fh=None):
    """取不透明像素最多的一帧，适合做展示格。"""
    im = asset(rel)
    n = im.width // fw
    best = max(range(n), key=lambda k: sum(1 for v in im.crop((k * fw, 0, k * fw + fw, fh or im.height)).getchannel('A').getdata() if v))
    return strip_frame(rel, best, fw, fh)


def crop_alpha(im):
    bb = im.getchannel('A').getbbox()
    return im.crop(bb) if bb else im


def ffmpeg():
    """ffmpeg 路径：环境变量 FFMPEG > imageio_ffmpeg 自带 > PATH。"""
    import os, shutil
    if os.environ.get('FFMPEG'):
        return os.environ['FFMPEG']
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    found = shutil.which('ffmpeg')
    if not found:
        raise SystemExit('找不到 ffmpeg：pip install imageio-ffmpeg，或设置环境变量 FFMPEG')
    return found


class Art:
    def __init__(self, name, w, h):
        self.name, self.w, self.h = name, w, h
        self.layers = {g: [] for g in GROUPS}
        self.texts, self.sources = [], []

    def add(self, g, name, im, x=0, y=0, clip=False):
        im = im.convert('RGBA'); x, y = int(round(x)), int(round(y))
        if clip:
            l, t = max(0, -x), max(0, -y)
            r, b = min(im.width, self.w - x), min(im.height, self.h - y)
            im = im.crop((l, t, r, b)); x, y = x + l, y + t
        assert x >= 0 and y >= 0 and x + im.width <= self.w and y + im.height <= self.h, (self.name, name, x, y, im.size)
        self.layers[g].append((name, im, x, y))
        return im

    # ---------- 文字 ----------
    def text(self, name, s, x, y, size=24, color=None, weight='Bold', align='left', maxw=None, shadow=None,
             edge=0, edge_color='#000000', group=TEXT):
        im = render_line(s, size, color or C['white'], weight, shadow, edge, edge_color)
        pad = edge + (6 if shadow else 0)
        if maxw is not None:
            assert im.width - pad * 2 <= maxw + 6, (self.name, s, im.width, maxw)
        if align == 'center':
            x -= im.width / 2
        elif align == 'right':
            x -= im.width - pad
        else:
            x -= pad
        y -= pad
        self.add(group, name, im, x, y)
        self.texts.append(dict(name=name, text=s, box=[int(x), int(y), int(x + im.width), int(y + im.height)], size=size, weight=weight))
        return im.width - pad * 2, im.height - pad * 2

    def rich(self, name, parts, x, y, size=24, weight='Bold', align='left'):
        im = rich_line(parts, size, weight)
        if align == 'center':
            x -= im.width / 2
        elif align == 'right':
            x -= im.width
        self.add(TEXT, name, im, x, y)
        self.texts.append(dict(name=name, text=''.join(p[0] for p in parts), box=[int(x), int(y), int(x + im.width), int(y + im.height)]))
        return im.width, im.height

    def para(self, name, s, x, y, maxw, size=22, color=None, weight='Regular', lh=1.55, align='left'):
        lines = wrap(s, size, maxw, weight)
        step = int(round(size * lh))
        for i, ln in enumerate(lines):
            xx = x + maxw / 2 if align == 'center' else x
            self.text('%s / 第%d行' % (name, i + 1), ln, xx, y + i * step, size, color or C['muted'], weight, align=align, maxw=maxw)
        return len(lines) * step

    # ---------- 图片 ----------
    def shot(self, key, x, y, w, crop=None, folder='截图', name=None, border=True, shadow_on=True, h=None):
        p = W / '素材' / folder / (key + '.png')
        im = Image.open(p).convert('RGB')
        if crop:
            im = im.crop(crop)
        if h is None:
            h = round(w * im.height / im.width)
        else:   # 指定高度时按目标比例居中裁切，保持等比
            tr = w / h
            if im.width / im.height > tr:
                nw = round(im.height * tr); l = (im.width - nw) // 2
                im = im.crop((l, 0, l + nw, im.height))
            else:
                nh = round(im.width / tr); t = (im.height - nh) // 2
                im = im.crop((0, t, im.width, t + nh))
        out = im.resize((w, h), LANCZOS)
        label = name or key
        if shadow_on:
            sh, pad = shadow(w + 8, h + 8, 12, 150)
            self.add(PANELS, label + ' / 投影', sh, x - 4 - pad, y - 4 - pad + 8, clip=True)
        if border:
            rim = Image.new('RGBA', (w + 8, h + 8), '#08090d')
            ImageDraw.Draw(rim).rectangle((0, 0, w + 7, h + 7), outline='#5a6286', width=2)
            self.add(PANELS, label + ' / 截图边框', rim, x - 4, y - 4)
        self.add(SHOTS, label + ' / 真实截图', out, x, y, clip=not border)
        self.sources.append(dict(key=key, folder=folder, file=str(p.relative_to(W)), sha256=sha(p), crop=crop,
                                 placed=[x, y, w, h], operation='crop + proportional resize only'))
        return h

    def pix(self, name, im, x, y, scale, group=ASSETS):
        """像素贴图整数倍放大后放置。"""
        return self.add(group, name, px(im, scale), x, y)

    def icon(self, name, rel, x, y, size, group=ASSETS):
        im = asset(rel)
        im = im.resize((size, size * im.height // im.width), NEAR)
        self.add(group, name, im, x, y)
        return im

    def image(self):
        out = Image.new('RGBA', (self.w, self.h), C['bg1'])
        for g in GROUPS:
            for _, layer, x, y in self.layers[g]:
                out.alpha_composite(layer, (x, y))
        return out.convert('RGB')

    def save(self, outdir='最终图片', psd=True):
        im = self.image()
        png = W / outdir / (self.name + '.png')
        im.save(png, optimize=True)
        count = sum(len(v) for v in self.layers.values())
        if psd:
            doc = PSDImage.new('RGB', (self.w, self.h), color=(0, 0, 0))
            for g in GROUPS:
                if not self.layers[g]:
                    continue
                group = doc.create_group(name=g)
                for n, layer, x, y in self.layers[g]:
                    group.append(doc.create_pixel_layer(layer, name=n, left=x, top=y, compression=Compression.RLE))
            doc._record.image_data.set_data([b.tobytes() for b in im.split()], doc._record.header)
            target = W / '分层PSD' / (self.name + '.psd')
            with open(target, 'wb') as fh:
                doc._record.write(fh)
            check = PSDImage.open(target)
            assert check.size == im.size
            assert ImageChops.difference(check.topil().convert('RGB'), im).getbbox() is None
        report = dict(name=self.name, size=list(im.size), layers=count, texts=self.texts, sources=self.sources,
                      png=str(png.relative_to(W)), png_sha256=sha(png), psd=bool(psd))
        (W / '工程' / '报告' / (self.name + '.json')).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
        print('EXPORTED', self.name, im.size, 'layers', count, flush=True)
        return im


# ---------------------------------------------------------------- 品牌元素（用户自己的既有素材，原样使用）
def brand_assets():
    """作者品牌素材（可选）：CFG['brand'] 里的 badge（角标图）、border（ICON 外框，可含角标）。
    没有图片时 brand_badge / icon_border 会用作者名程序化画一个同风格的角标和外框。"""
    out = {}
    for key, default in (('badge', '素材/品牌/brand.png'), ('border', '素材/品牌/pack_icon_边框.png')):
        rel = cfg('brand.' + key, default)
        if rel and (W / rel).exists():
            out[key] = Image.open(W / rel).convert('RGBA')
    return out


BANNER_RATIO = 904 / 112          # 横幅宽高比（与用户原横幅一致）


def banner_images(w, text, h=None):
    """与种子猫角标同色的渐变底板和白字日期层。"""
    h = h or round(w / BANNER_RATIO)
    base = hgrad(w, h, cfg('brand.banner_from', '#4da4c3'), cfg('brand.banner_to', '#30cacd'))
    words = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(words)
    size = int(h * .74)
    f = font(size, 'Black')
    depth = max(2, size // 18)
    left, top, right, bottom = f.getbbox(text)
    tx, ty = (w - left - right) // 2, (h - top - bottom - depth) // 2
    ink = '#0B334A'
    for offset, color in ((depth, ink), (0, 'white')):
        d.text((tx, ty + offset), text, font=f, fill=color,
               stroke_width=max(1, size // 22), stroke_fill=ink)
    return base, words


def update_banner(a, x, y, w, text=None):
    """“YYYY年M月更新”横幅，两层（底板 / 文字），返回高度。"""
    base, words = banner_images(w, text or update_label())
    a.add(BRAND, '更新横幅 / 底板', base, x, y)
    a.add(BRAND, '更新横幅 / 文字', words, x, y)
    return base.height


def badge_image(w, text=None):
    """作者角标：有 brand.badge 图片就缩放使用，否则程序化画（蓝青渐变底 + 白色粗字黑投影）。"""
    B = brand_assets()
    if 'badge' in B:
        im = B['badge']
        return im.resize((w, round(w * im.height / im.width)), NEAR)
    text = text or cfg('author', '')
    h = round(w * 160 / 404)
    im = hgrad(w, h, '#3ab7e6', '#3fe6e0')
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1 + h // 3), radius=h // 3, fill=255)
    im.putalpha(m)
    size = int(h * .72)
    t = render_line(text, size, '#ffffff', 'Black', edge=max(1, size // 30), edge_color='#000000')
    sh = render_line(text, size, '#000000', 'Black', edge=max(1, size // 30), edge_color='#000000')
    ox, oy = (w - t.width) // 2, (h - t.height) // 2
    im.alpha_composite(sh, (ox + max(2, size // 24), oy + max(2, size // 24)))
    im.alpha_composite(t, (ox, oy))
    return im


def brand_badge(a, x, y, w):
    im = badge_image(w)
    a.add(BRAND, '作者角标', im, x, y)
    return im.height


def icon_border(a):
    """ICON 最上层的外框：有 brand.border 图片（用户手做，含角标）就原样叠加，否则画灰色边框 + 右上角作者角标。"""
    B = brand_assets()
    if 'border' in B and B['border'].size == (a.w, a.h):
        a.add(BRAND, '用户原边框与角标', B['border'], 0, 0)
        return
    edge = Image.new('RGBA', (a.w, a.h))
    d = ImageDraw.Draw(edge)
    d.rectangle((0, 0, a.w - 1, a.h - 1), outline=(71, 71, 71, 255), width=12)
    d.line((a.w - 12, 12, a.w - 12, a.h - 1), fill=(128, 128, 128, 255), width=12)
    d.line((12, a.h - 12, a.w - 1, a.h - 12), fill=(128, 128, 128, 255), width=12)
    a.add(BRAND, '外框', edge)
    if cfg('author', None):
        im = badge_image(int(a.w * .405))
        a.add(BRAND, '作者角标', im, a.w - 12 - im.width, 12)


def vignette(w, h, strength=.75):
    import numpy as np
    y, x = np.mgrid[:h, :w]
    d = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2)
    arr = np.zeros((h, w, 4), dtype='uint8')
    arr[..., 3] = (np.clip(d - .55, 0, 1) / .9 * 255 * strength).clip(0, 255).astype('uint8')
    return Image.fromarray(arr, 'RGBA')


def dark_bg(a, texture='原版纹理/deepslate_tiles.png', gx=.5, gy=.45, strength=.22, glow=None, core=None, tile_scale=5):
    """深色底 + 原版方块纹理 + 主题色背光 + 四周压暗。"""
    a.add(BG, '深色渐变底', vgrad(a.w, a.h, C['bg0'], C['bg1']))
    if texture and (W / '素材' / texture).exists():
        a.add(BG, '原版纹理 / 低对比', tile(texture, a.w, a.h, tile_scale, alpha=40))
    a.add(BG, '主题背光', radial(a.w, a.h, a.w * gx, a.h * gy, a.w * .40, a.h * .42, glow or C['red2'], strength))
    a.add(BG, '核心光', radial(a.w, a.h, a.w * gx, a.h * gy, a.w * .18, a.h * .18, core or C['gold'], strength * .7))
    a.add(BG, '四周压暗', vignette(a.w, a.h))


def photo_bg(a, key, crop=None, side='left', dark=.86, folder='游戏画面'):
    """游戏实拍作整张底图，文字一侧压暗。

    注意：实拍必须进 BG 组。a.shot 默认放 SHOTS 组，而 SHOTS 在 PANELS 之上，
    压暗层和物品格底板会被实拍盖住（2026-11 横扫攻击物料踩过）。"""
    a.shot(key, 0, 0, a.w, crop=crop, folder=folder, name='背景 / 游戏实拍', border=False, shadow_on=False, h=a.h)
    a.layers[BG].append(a.layers[SHOTS].pop())
    g = Image.new('RGBA', (a.w, a.h))
    d = ImageDraw.Draw(g)
    for x in range(a.w):
        t = x / a.w if side == 'left' else 1 - x / a.w
        d.line((x, 0, x, a.h), fill=(10, 11, 16, int(255 * dark * max(0, 1 - t * 1.6) ** 1.1)))
    a.add(PANELS, '背景 / 文字侧压暗', g)
    a.add(PANELS, '背景 / 底部压暗', vgrad(a.w, a.h, '#0a0b1000', '#0a0b10b0'))
