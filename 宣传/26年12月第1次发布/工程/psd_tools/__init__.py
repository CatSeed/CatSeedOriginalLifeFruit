# -*- coding: utf-8 -*-
"""本项目内置的最小分层 PSD 读写实现。

原先宣传物料生成器依赖外部 `psd-tools`，该离线目录已失效。这里只实现
生成器真正用到的子集：8 位 RGB 文档、分组、像素图层、原始／RLE 通道
数据、合并预览图，以及写完后回读校验所需的接口。

支持的 API 与 `psd-tools` 保持一致，便于原有脚本直接改用：

    from psd_tools import PSDImage
    from psd_tools.constants import Compression
    doc = PSDImage.new('RGB', (w, h), color=(0, 0, 0))
    group = doc.create_group(name='Group')
    layer = doc.create_pixel_layer(image, name='Layer', left=x, top=y,
                                   compression=Compression.RLE)
    group.append(layer)
    doc._record.image_data.set_data([b.tobytes() for b in im.split()],
                                    doc._record.header)
    doc._record.write(path)
    check = PSDImage.open(path)          # 回读
    check.size, check.topil(), check.descendants()
"""

from .constants import ColorMode, Compression, SectionDivider

__all__ = ['PSDImage', 'Layer', 'Compression', 'ColorMode', 'SectionDivider',
           'PsdError']

import struct

try:
    from PIL import Image
except ImportError:  # pragma: no cover - 生成器环境一定装有 Pillow
    Image = None


class PsdError(RuntimeError):
    """PSD 结构不符合预期时抛出。"""


# ---------------------------------------------------------------- 编码工具

def _rle_encode(data):
    """PackBits 编码单行数据，用于 PSD 的 RLE 压缩。"""
    out = bytearray()
    i, n = 0, len(data)
    while i < n:
        run = 1
        while i + run < n and run < 128 and data[i + run] == data[i]:
            run += 1
        if run >= 3:
            out.append(256 - (run - 1))
            out.append(data[i])
            i += run
            continue
        start = i
        i += 1
        while i < n and i - start < 128:
            if i + 2 < n and data[i] == data[i + 1] == data[i + 2]:
                break
            i += 1
        length = i - start
        out.append(length - 1)
        out.extend(data[start:i])
    return bytes(out)


def _rle_pack(plane, width, height):
    """按行打包，前面是每行的 2 字节长度表。"""
    rows = []
    for y in range(height):
        rows.append(_rle_encode(bytes(plane[y * width:(y + 1) * width])))
    table = b''.join(struct.pack('>H', len(row)) for row in rows)
    return table + b''.join(rows)


def _rle_unpack(chunk, height):
    """解码 RLE 通道数据；chunk 不含 2 字节压缩标记。"""
    counts = struct.unpack('>%dH' % height, chunk[:2 * height])
    pos = 2 * height
    out = bytearray()
    for count in counts:
        end = pos + count
        while pos < end:
            flag = chunk[pos]
            if flag > 128:
                out.extend(bytes([chunk[pos + 1]]) * (257 - flag))
                pos += 2
            elif flag < 128:
                length = flag + 1
                out.extend(chunk[pos + 1:pos + 1 + length])
                pos += 1 + length
            else:  # 128 是空操作
                pos += 1
        pos = end
    return bytes(out)


def _channel_data(plane, width, height, compression):
    # 通道既可能是 bytes，也可能是 Pillow 的 L 模式图像（split() 的结果）。
    if hasattr(plane, 'tobytes'):
        plane = plane.tobytes()
    if compression == Compression.RLE:
        body = struct.pack('>H', Compression.RLE) + _rle_pack(plane, width, height)
    else:
        body = struct.pack('>H', Compression.RAW) + bytes(plane)
    if len(body) % 2:
        body += b'\0'
    return body


def _pascal_name(name):
    """图层名使用 Pascal 字符串，补齐到 4 字节边界。"""
    data = name.encode('latin-1', 'replace')[:255]
    body = bytes([len(data)]) + data
    return body + b'\0' * ((-len(body)) % 4)


def _luni_block(name):
    """Unicode 图层名（中文名必需），补齐到偶数长度。"""
    text = name.encode('utf-16-be')
    body = struct.pack('>I', len(text) // 2) + text
    if len(body) % 2:
        body += b'\0'
    return struct.pack('>4s4sI', b'8BIM', b'luni', len(body)) + body


def _lsct_block(kind):
    return struct.pack('>4s4sIi', b'8BIM', b'lsct', 4, kind)


# ---------------------------------------------------------------- 数据模型

class _ImageData(object):
    """合并预览图数据；生成器通过 set_data 写入三条颜色平面。"""

    def __init__(self, document):
        self.document = document
        self.planes = None

    @property
    def header(self):
        return self.document

    def set_data(self, planes, header=None):
        planes = [bytes(plane) for plane in planes]
        expected = self.document.width * self.document.height
        for plane in planes:
            if len(plane) != expected:
                raise PsdError('平面长度与画布不一致：%d != %d' % (len(plane), expected))
        self.planes = planes

    def composite(self):
        if self.planes is None or Image is None:
            return None
        size = (self.document.width, self.document.height)
        channels = [Image.frombytes('L', size, plane) for plane in self.planes[:3]]
        return Image.merge('RGB', channels)


class Layer(object):
    """一个像素图层或分组。"""

    def __init__(self, name, image=None, left=0, top=0, kind='pixel',
                 compression=Compression.RLE, section=None):
        self.name = name
        self.image = image
        self.left = left
        self.top = top
        self.kind = kind
        self.compression = compression
        self.section = section
        self.children = []
        self.parent = None

    def append(self, child):
        # 与 psd-tools 一致：重新挂到新父级时从原父级移除，避免重复写入。
        parent = getattr(child, 'parent', None)
        if parent is not None and hasattr(parent, 'remove'):
            parent.remove(child)
        child.parent = self
        self.children.append(child)
        return child

    def remove(self, child):
        if child in self.children:
            self.children.remove(child)
        child.parent = None

    def __repr__(self):
        return '<Layer %s %r %s>' % (self.kind, self.name, self.image.size if self.image else None)

    def descendants(self):
        for child in self.children:
            yield child
            for item in child.descendants():
                yield item

    # ---- 写入

    def _record(self):
        if self.kind == 'group':
            top = left = bottom = right = 0
            channel_info = b''
            channels = []
            count = 0
        else:
            left, top = int(self.left), int(self.top)
            right = left + self.image.width
            bottom = top + self.image.height
            planes = list(self.image.convert('RGBA').split())
            channels, channel_info = [], b''
            for index, plane in enumerate(planes):
                identifier = index if index < 3 else -1
                data = _channel_data(plane, self.image.width, self.image.height, self.compression)
                channels.append(data)
                channel_info += struct.pack('>hI', identifier, len(data))
            count = len(planes)
        extra = b''
        extra += struct.pack('>I', 0)          # 图层蒙版
        extra += struct.pack('>I', 0)          # 混合范围
        extra += _pascal_name(self.name)
        extra += _luni_block(self.name)
        if self.section is not None:
            extra += _lsct_block(self.section)
        extra += b'\0' * ((-len(extra)) % 4)
        record = struct.pack('>iiiiH', top, left, bottom, right, count)
        record += channel_info
        record += b'8BIM' + b'norm'            # 混合模式：正常
        # 不透明度、剪切、标记、填充；bit3 表示 Photoshop 5.0 以上，
        # bit0/bit1 保持 0（未锁定透明、未隐藏）。
        record += struct.pack('>BBBB', 255, 0, 0x08, 0)
        record += struct.pack('>I', len(extra)) + extra
        return record, channels

    def _records(self):
        """分组需要三条记录：起始标记、子层、结束标记。"""
        if self.kind == 'group':
            start = Layer(self.name, kind='group', section=SectionDivider.OPEN_FOLDER)
            record, channels = start._record()
            out = [(record, channels)]
            for child in self.children:
                out.extend(child._records())
            end = Layer(self.name, kind='group', section=SectionDivider.BOUNDING)
            record, channels = end._record()
            out.append((record, channels))
            return out
        return [self._record()]


class PSDImage(object):
    """PSD 文档。new() 用于创建，open() 用于回读。"""

    def __init__(self, width, height, color=(0, 0, 0)):
        self.width, self.height = int(width), int(height)
        self.color = tuple(color)
        self.children = []
        self._record = _Record(self)

    # ---- 创建

    @classmethod
    def new(cls, mode, size, color=(0, 0, 0)):
        if mode != 'RGB':
            raise PsdError('只支持 RGB 文档：%s' % mode)
        document = cls(size[0], size[1], color)
        if Image is not None:
            solid = Image.new('RGB', (document.width, document.height), document.color)
            document._record.image_data.set_data([band.tobytes() for band in solid.split()])
        return document

    @property
    def size(self):
        return (self.width, self.height)

    def create_group(self, name='Group'):
        group = Layer(name, kind='group')
        group.parent = self
        self.children.append(group)
        return group

    def create_pixel_layer(self, image, name='Layer', left=0, top=0,
                           compression=Compression.RLE, **kwargs):
        layer = Layer(name, image=image.convert('RGBA'), left=left, top=top,
                      compression=compression)
        layer.parent = self
        self.children.append(layer)
        return layer

    def remove(self, child):
        """支持把图层从文档根移到分组（Layer.append 会调用）。"""
        if child in self.children:
            self.children.remove(child)
        child.parent = None

    def descendants(self):
        for child in self.children:
            yield child
            for item in child.descendants():
                yield item

    def composite(self):
        return self._record.image_data.composite()

    def topil(self, apply_icc=True):
        composite = self.composite()
        if composite is None:
            raise PsdError('文档没有合并预览图')
        return composite

    # ---- 回读

    @classmethod
    def open(cls, path):
        with open(str(path), 'rb') as source:
            return cls._parse(source.read())

    @classmethod
    def _parse(cls, data):
        if data[:4] != b'8BPS':
            raise PsdError('不是 PSD 文件')
        version, = struct.unpack('>H', data[4:6])
        if version != 1:
            raise PsdError('不支持 PSD 版本 %d' % version)
        channels, height, width, depth, mode = struct.unpack('>HIIHH', data[12:26])
        if depth != 8 or mode != 3:
            raise PsdError('只支持 8 位 RGB：depth=%d mode=%d' % (depth, mode))
        document = cls(width, height)
        pos = 26
        for _ in range(2):                       # 颜色模式数据、图像资源
            length, = struct.unpack('>I', data[pos:pos + 4])
            pos += 4 + length
        section_length, = struct.unpack('>I', data[pos:pos + 4])
        pos += 4
        section_end = pos + section_length
        if section_length:
            info_length, = struct.unpack('>I', data[pos:pos + 4])
            pos += 4
            info_end = pos + info_length
            count, = struct.unpack('>h', data[pos:pos + 2])
            pos += 2
            records = []
            for _ in range(abs(count)):
                record, pos = cls._read_record(data, pos)
                records.append(record)
            for record in records:               # 逐层通道数据
                record['channels'] = []
                for identifier, length in record['channel_info']:
                    record['channels'].append((identifier, data[pos:pos + length]))
                    pos += length
            document._build_tree(records)
            pos = info_end
        pos = section_end
        document._record.image_data.planes = cls._read_composite(
            data, pos, width, height, channels)
        return document

    @staticmethod
    def _read_record(data, pos):
        top, left, bottom, right = struct.unpack('>iiii', data[pos:pos + 16])
        pos += 16
        count, = struct.unpack('>H', data[pos:pos + 2])
        pos += 2
        channel_info = []
        for _ in range(count):
            identifier, length = struct.unpack('>hI', data[pos:pos + 6])
            pos += 6
            channel_info.append((identifier, length))
        pos += 8                                  # 混合模式签名与键
        opacity, clipping, flags, filler = struct.unpack('>BBBB', data[pos:pos + 4])
        pos += 4
        extra_length, = struct.unpack('>I', data[pos:pos + 4])
        pos += 4
        extra_end = pos + extra_length
        name, section = '', None
        cursor = pos
        mask_length, = struct.unpack('>I', data[cursor:cursor + 4])
        cursor += 4 + mask_length
        ranges_length, = struct.unpack('>I', data[cursor:cursor + 4])
        cursor += 4 + ranges_length
        name_length = data[cursor]
        name = data[cursor + 1:cursor + 1 + name_length].decode('latin-1', 'replace')
        # Pascal 字符串补齐到 4 字节边界，必须按补齐后的长度前进。
        cursor += 4 * ((1 + name_length + 3) // 4)
        while cursor + 12 <= extra_end:
            signature, key = data[cursor:cursor + 4], data[cursor + 4:cursor + 8]
            length, = struct.unpack('>I', data[cursor + 8:cursor + 12])
            body = data[cursor + 12:cursor + 12 + length]
            if key == b'luni' and len(body) >= 4:
                units, = struct.unpack('>I', body[:4])
                name = body[4:4 + units * 2].decode('utf-16-be', 'replace')
            elif key == b'lsct' and len(body) >= 4:
                section, = struct.unpack('>i', body[:4])
            cursor += 12 + length + (length % 2)
        return dict(top=top, left=left, bottom=bottom, right=right,
                    channel_info=channel_info, opacity=opacity, flags=flags,
                    name=name, section=section), extra_end

    def _build_tree(self, records):
        """按 lsct 标记把扁平记录还原成分组结构。"""
        stack = [self]
        for record in records:
            section = record['section']
            if section in (SectionDivider.OPEN_FOLDER, SectionDivider.CLOSED_FOLDER):
                group = Layer(record['name'], kind='group', section=section)
                stack[-1].children.append(group)
                stack.append(group)
            elif section == SectionDivider.BOUNDING:
                if len(stack) > 1:
                    stack.pop()
            else:
                width = record['right'] - record['left']
                height = record['bottom'] - record['top']
                image = self._layer_image(record, width, height)
                layer = Layer(record['name'], image=image, left=record['left'],
                              top=record['top'])
                stack[-1].children.append(layer)

    @staticmethod
    def _layer_image(record, width, height):
        if Image is None or width <= 0 or height <= 0:
            return None
        planes = {}
        for identifier, chunk in record['channels']:
            if len(chunk) < 2:
                continue
            compression, = struct.unpack('>H', chunk[:2])
            body = chunk[2:]
            if compression == Compression.RLE:
                raw = _rle_unpack(body, height)
            elif compression == Compression.RAW:
                raw = body[:width * height]
            else:                              # 其它压缩方式不解析像素
                continue
            if len(raw) < width * height:
                raw = raw + b'\0' * (width * height - len(raw))
            planes[identifier] = raw
        if not planes:
            return None
        channels = []
        for identifier in (0, 1, 2, -1):
            if identifier in planes:
                channels.append(Image.frombytes('L', (width, height), planes[identifier]))
        if len(channels) == 4:
            return Image.merge('RGBA', channels)
        if len(channels) == 3:
            return Image.merge('RGB', channels).convert('RGBA')
        return channels[0].convert('RGBA')

    @staticmethod
    def _read_composite(data, pos, width, height, channels):
        compression, = struct.unpack('>H', data[pos:pos + 2])
        pos += 2
        planes = []
        count = max(3, channels)
        for _ in range(count):
            if compression == Compression.RLE:
                counts = struct.unpack('>%dH' % height, data[pos:pos + 2 * height])
                total = sum(counts)
                planes.append(_rle_unpack(data[pos:pos + 2 * height + total], height))
                pos += 2 * height + total
            elif compression == Compression.RAW:
                planes.append(data[pos:pos + width * height])
                pos += width * height
            else:
                raise PsdError('不支持的合并图压缩方式 %d' % compression)
        return planes


class _Record(object):
    """兼容 psd-tools 的 `doc._record` 入口。"""

    def __init__(self, document):
        self.document = document
        self.image_data = _ImageData(document)

    @property
    def header(self):
        # psd-tools 让调用方把 header 一并传回 set_data；这里只需要文档本身。
        return self.document

    def write(self, target):
        data = self.build()
        if hasattr(target, 'write'):
            target.write(data)
        else:
            with open(str(target), 'wb') as output:
                output.write(data)

    def build(self):
        document = self.document
        header = struct.pack('>4sH6sHIIHH', b'8BPS', 1, b'\0' * 6, 3,
                             document.height, document.width, 8, 3)
        records, channels = [], []
        for child in document.children:
            for record, channel_list in child._records():
                records.append(record)
                channels.extend(channel_list)
        body = struct.pack('>h', len(records)) + b''.join(records) + b''.join(channels)
        if len(body) % 2:
            body += b'\0'
        layer_info = struct.pack('>I', len(body)) + body
        global_mask = struct.pack('>I', 0)
        section = layer_info + global_mask
        planes = self.image_data.planes
        if planes is None:
            if Image is None:
                raise PsdError('缺少合并预览图')
            solid = Image.new('RGB', (document.width, document.height), document.color)
            planes = [band.tobytes() for band in solid.split()]
        image = struct.pack('>H', Compression.RAW) + b''.join(planes[:3])
        return (header + struct.pack('>I', 0) + struct.pack('>I', 0) +
                struct.pack('>I', len(section)) + section + image)
