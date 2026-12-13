# -*- coding: utf-8 -*-
"""本项目 PSD 读写器用到的常量。

数值与 PSD 文件格式规范及 psd-tools 保持一致，便于原有脚本直接替换。
"""


class Compression(object):
    RAW = 0
    RLE = 1
    ZIP = 2
    ZIP_WITH_PREDICTION = 3


class ColorMode(object):
    BITMAP = 0
    GRAYSCALE = 1
    INDEXED = 2
    RGB = 3
    CMYK = 4
    MULTICHANNEL = 7
    DUOTONE = 8
    LAB = 9


class SectionDivider(object):
    """图层分界类型（lsct）。"""
    OTHER = 0
    OPEN_FOLDER = 1
    CLOSED_FOLDER = 2
    BOUNDING = 3
