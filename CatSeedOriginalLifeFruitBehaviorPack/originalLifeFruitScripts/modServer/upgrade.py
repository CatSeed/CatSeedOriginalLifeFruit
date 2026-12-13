# -*- coding: utf-8 -*-
"""一次强化只修改选中的果实和本次实际用到的材料格。"""

import json
import random

import mod.server.extraServerApi as serverApi
from originalLifeFruitScripts import modCommon

INVENTORY = serverApi.GetMinecraftEnum().ItemPosType.INVENTORY
POWDER = modCommon.ItemPowder
LEVEL = 'OriginalLifeFruit.Level'
CHANCE = 'OriginalLifeFruit.Chance'


def _native(value):
    # SDK 写入嵌套 NBT 需要 UTF-8 str。复制时保留附魔元组和未知字段。
    if isinstance(value, unicode):
        return value.encode('utf-8')
    if isinstance(value, dict):
        return dict((_native(k), _native(v)) for k, v in value.iteritems())
    if isinstance(value, list):
        return [_native(v) for v in value]
    if isinstance(value, tuple):
        return tuple(_native(v) for v in value)
    return value


def _read(comp, slot):
    return _native(comp.GetPlayerItem(INVENTORY, slot, True))


def _integer(value):
    return isinstance(value, (int, long)) and not isinstance(value, bool)


def _legacy(item):
    extra = item.get('extraId')
    if extra:
        try:
            data = json.loads(extra)
            if isinstance(data, dict) and ('level' in data or 'chance' in data):
                return data
        except (ValueError, TypeError):
            pass
    return {}


def _value(tag):
    return tag.get('__value__') if isinstance(tag, dict) else tag


def levelAndChance(item):
    tags = item.get('userData')
    if tags is None:
        tags = {}
    if not isinstance(tags, dict):
        return None, None
    old = _legacy(item) if LEVEL not in tags or CHANCE not in tags else {}
    # 缺失的等级按普通果实处理，已有但损坏的等级不能用于食用或强化。
    level = _value(tags.get(LEVEL, old.get('level', 0)))
    if not _integer(level) or not 0 <= level < 2147483647:
        return None, None
    chance = _value(tags.get(CHANCE, old.get('chance', 100)))
    if item.get('newItemName') == modCommon.ItemFadeFruit:
        chance = 100
    return level, chance


def _upgraded(item, level, chance):
    result = _native(item)
    tags = result.get('userData') or {}
    result['userData'] = tags
    tags[LEVEL] = {'__type__': 3, '__value__': level}
    tags[CHANCE] = {'__type__': 3, '__value__': chance}
    # 兼容旧版 JSON，保留其他模组的标识和附加字段。
    old = _legacy(item)
    if old or not item.get('extraId'):
        old.update(level=level, chance=chance)
        result['extraId'] = json.dumps(old)
        if 'ItemExtraID' in tags:
            tags['ItemExtraID'] = {'__type__': 8, '__value__': result['extraId']}
    return result


def _same(actual, expected):
    if actual == expected:
        return True
    # 引擎可能在首次写入 extraId 时补上等值的 NBT 镜像。
    if not actual or not expected or not expected.get('extraId'):
        return False
    tags = dict(actual.get('userData') or {})
    if tags.pop('ItemExtraID', None) != {'__type__': 8, '__value__': expected['extraId']}:
        return False
    return dict(actual, userData=tags) == expected


def _powderCount(item):
    if not item or item.get('newItemName') != POWDER:
        return 0
    amount = item.get('count')
    return amount if _integer(amount) and amount > 0 else 0


def _powderPlan(comp, count, fruitSlot):
    plan = []
    for slot in xrange(36):
        if slot == fruitSlot:
            continue
        item = comp.GetPlayerItem(INVENTORY, slot, True)
        amount = _powderCount(item)
        if not amount:
            continue
        item = _native(item)
        take = min(amount, count)
        after = dict(item, count=amount - take) if amount > take else None
        plan.append((slot, item, after))
        count -= take
        if count == 0:
            return plan
    return None


def _restore(comp, playerId, touched):
    restored = True
    for slot, before, after in reversed(touched):
        try:
            current = _read(comp, slot)
            if current == before:
                continue
            # 只撤销仍是本次预期写入的槽位，不能覆盖回调放入的新物品。
            if not _same(current, after):
                restored = False
                continue
            if after and before['newItemName'] == POWDER:
                ok = comp.SetInvItemNum(slot, before['count'])
            else:
                ok = comp.SpawnItemToPlayerInv(_native(before), playerId, slot)
            actual = _read(comp, slot)
            if not ok or not _same(actual, before):
                restored = False
        except Exception:
            restored = False
    return restored


class UpgradeSession(object):
    def __init__(self, playerId, sessionId, comp):
        self.playerId = playerId
        self.sessionId = sessionId
        self.closed = False
        self.requestId = self.nextRequest()
        self.dimension = self._dimension()
        self.slot = comp.GetSelectSlotId()
        self.item = _read(comp, self.slot) if _integer(self.slot) and 0 <= self.slot < 9 else None

    @staticmethod
    def nextRequest():
        return '%032x' % random.getrandbits(128)

    def matches(self, event):
        sessionId = event.get('sessionId')
        return _integer(sessionId) and sessionId == self.sessionId

    def _dimension(self):
        return serverApi.GetEngineCompFactory().CreateDimension(self.playerId).GetEntityDimensionId()

    def info(self):
        if not self.item or self.item.get('newItemName') not in modCommon.Fruits:
            return None
        if not _integer(self.dimension) or self.dimension < 0:
            return None
        count = self.item.get('count')
        if not _integer(count) or not 1 <= count <= 64:
            return None
        level, chance = levelAndChance(self.item)
        if level is None or not _integer(chance) or not 0 <= chance <= 100:
            return None
        return {'level': level, 'chance': chance, 'count': count}

    def snapshot(self, comp):
        # 仅打开和结算时统计背包。实际扣除仍按提交时的完整物品重新核验。
        info = self.info()
        if info:
            info['itemName'] = self.item['newItemName']
            # 背包统计只用于展示，读取失败不能把已完成的强化报成异常。
            try:
                items = comp.GetPlayerAllItems(INVENTORY, False)
            except Exception:
                return info
            if items and len(items) >= 36:
                info['powderCount'] = sum(_powderCount(item) for item in items[:36])
        return info

    def _selected(self, comp):
        return not self.closed and comp.GetSelectSlotId() == self.slot and self._dimension() == self.dimension

    def attempt(self, comp):
        info = self.info()
        if not info or not self._selected(comp) or _read(comp, self.slot) != self.item:
            return '§4果实已变化，请重新打开', False

        count = info['count']
        plan = _powderPlan(comp, count, self.slot)
        if plan is None:
            return '§4烈焰粉不足，本次需要 %d 个' % count, True

        fade = self.item['newItemName'] == modCommon.ItemFadeFruit
        success = fade or info['chance'] > random.randint(0, 99)
        target = self.item
        if success:
            chance = 100 if fade else random.randint(10, 100)
            target = _upgraded(self.item, info['level'] + 1, chance)
            plan.append((self.slot, self.item, target))

        touched = []
        try:
            for slot, before, after in plan:
                if not self._selected(comp) or _read(comp, slot) != before:
                    raise ValueError('slot changed')
                # 即便接口返回 False 或抛错，也可能已经修改了物品。
                touched.append((slot, before, after))
                if slot == self.slot:
                    ok = comp.SpawnItemToPlayerInv(_native(after), self.playerId, slot)
                else:
                    ok = comp.SetInvItemNum(slot, after['count'] if after else 0)
                if not ok or not _same(_read(comp, slot), after):
                    raise ValueError('write failed')

            current = _read(comp, self.slot)
            if not self._selected(comp) or not _same(current, target):
                raise ValueError('fruit changed')
            if any(not _same(_read(comp, i), after) for i, _, after in plan if i != self.slot):
                raise ValueError('powder changed')
        except Exception:
            if not _restore(comp, self.playerId, touched):
                return '§4恢复异常，请核对背包', False
            return '§4强化中止，请重新打开', False

        self.item = current
        result = '§2强化成功' if success else '§4强化失败'
        return '%s，已消耗 %d 个烈焰粉' % (result, count), True
