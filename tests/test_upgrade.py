# -*- coding: utf-8 -*-
"""Python 2.7 offline regression tests. Run with python -B -m unittest discover -s tests."""
import copy
import json
import os
import sys
import types
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                'CatSeedOriginalLifeFruitBehaviorPack'))


def module(name):
    obj = types.ModuleType(name)
    sys.modules[name] = obj
    if '.' in name:
        parent, key = name.rsplit('.', 1)
        setattr(sys.modules[parent], key, obj)
    return obj


class System(object):
    def __init__(self, *args):
        self.sent = []
        self.handlers = {}

    def ListenForEvent(self, namespace, system, name, owner, callback):
        assert name not in self.handlers
        self.handlers[name] = callback

    def NotifyToClient(self, player, name, data):
        assert player == 'A'
        self.sent.append((name, copy.deepcopy(data)))

    def NotifyToServer(self, name, data):
        self.sent.append((name, dict(data, __id__='A')))


class Inventory(object):
    def __init__(self):
        self.selected = 0
        self.dimension = 0
        self.slots = [None] * 36
        self.writes = []
        self.onWrite = None

    def GetSelectSlotId(self):
        return self.selected

    def GetEntityDimensionId(self):
        return self.dimension

    def GetPlayerItem(self, kind, slot, withData):
        assert kind == 0 and withData
        return copy.deepcopy(self.slots[slot])

    def GetPlayerAllItems(self, kind, withData):
        assert kind == 0 and not withData
        return copy.deepcopy(self.slots)

    def SetInvItemNum(self, slot, count):
        assert self.slots[slot]['newItemName'] == upgrade.POWDER
        return self.write(slot, dict(self.slots[slot], count=count) if count else None)

    def SpawnItemToPlayerInv(self, item, player, slot):
        assert player == 'A'
        return self.write(slot, item)

    def write(self, slot, item):
        self.writes.append(slot)
        self.slots[slot] = copy.deepcopy(item)
        if self.onWrite:
            return self.onWrite(slot)
        return True


class Factory(object):
    def __init__(self):
        self.inv = Inventory()
        self.timers = []

    def CreateItem(self, player):
        assert player in ('A', 'level')
        return self if player == 'level' else self.inv

    def GetItemBasicInfo(self, name, aux):
        return {'itemName': '褪命之果' if name == cfg.ItemFadeFruit else '生命之果'}

    def AddTimer(self, seconds, callback, *args):
        self.timers.append((callback, args))
        return self.timers[-1]

    def CancelTimer(self, timer):
        self.timers.remove(timer)

    CreateDimension = lambda self, player: self.inv
    CreateGame = CreatePlayer = CreateExtraData = lambda self, target: self
    GetUserDataInEvent = GetExtraData = lambda self, name: None
    SetExtraData = lambda self, key, value: True
    isSneaking = lambda self: True


class Button(object):
    def asButton(self):
        return self

    asLabel = asImage = asItemRenderer = asButton
    SetAnchorFrom = SetAnchorTo = lambda self, anchor: True
    SetSpriteClipRatio = lambda self, ratio: setattr(self, 'clip', ratio)

    def SetFullSize(self, axis, params):
        assert axis == 'x' and params['followType'] == 'parent'
        self.width = params['relativeValue']
        return True

    SetUiItem = lambda self, name, aux: setattr(self, 'item', (name, aux))
    AddTouchEventParams = lambda self, args: setattr(self, 'swallow', args['isSwallow'])
    SetButtonTouchDownCallback = lambda self, fn: setattr(self, 'down', fn)
    SetButtonTouchUpCallback = lambda self, fn: setattr(self, 'up', fn)
    SetButtonTouchCancelCallback = lambda self, fn: setattr(self, 'cancel', fn)
    SetTouchEnable = lambda self, flag: setattr(self, 'enabled', flag)
    SetText = lambda self, text: setattr(self, 'text', text)

    def click(self):
        self.down({})
        self.up({})


class Screen(object):
    def __init__(self, *args):
        self.controls = {}

    def GetBaseUIControl(self, path):
        return self.controls.setdefault(path, Button())


class Binder(object):
    BF_ButtonClickUp = 1
    binding = staticmethod(lambda *args: lambda function: function)


module('mod')
module('mod.server')
module('mod.client')
module('mod.client.ui')
module('mod.client.ui.screenNode').ScreenNode = Screen
serverApi = module('mod.server.extraServerApi')
clientApi = module('mod.client.extraClientApi')
factory = Factory()
for api in (serverApi, clientApi):
    api.GetEngineSystemName = api.GetEngineNamespace = lambda: 'engine'
    api.GetLevelId = lambda: 'level'
    api.GetEngineCompFactory = lambda: factory
    api.GetMinecraftEnum = lambda: serverApi
serverApi.ItemPosType = type('Pos', (), {'INVENTORY': 0})
serverApi.GetPlayerList = lambda: ['A', 'B']
serverApi.GetServerSystemCls = clientApi.GetClientSystemCls = lambda: System
clientApi.GetScreenNodeCls = lambda: Screen
clientApi.GetViewBinderCls = lambda: Binder

from originalLifeFruitScripts import modCommon as cfg
from originalLifeFruitScripts.modClient import OriginalLifeFruitClientSystem, IntensifyUI
from originalLifeFruitScripts.modServer import OriginalLifeFruitServerSystem, upgrade


class UpgradeTest(unittest.TestCase):
    def setUp(self):
        factory.inv = self.inv = Inventory()
        factory.timers = []
        self.server = OriginalLifeFruitServerSystem('mod', 'server')
        self.client = OriginalLifeFruitClientSystem('mod', 'client')
        clientApi.GetSystem = lambda *args: self.client
        clientApi.PushScreen = lambda *args: IntensifyUI('mod', 'screen', {})
        clientApi.GetTopUINode = lambda: self.client.intensifyUI
        clientApi.PopScreen = lambda: self.client.intensifyUI.Destroy()
        self.slots = self.inv.slots
        self.slots[0] = {'newItemName': cfg.ItemFruit, 'count': 64, 'newAuxValue': 0}
        for slot in (1, 10, 35):
            self.slots[slot] = {'newItemName': upgrade.POWDER, 'count': 64}

    def open(self):
        self.server.onClickHUD({'__id__': 'A'})
        name, data = self.server.sent.pop()
        self.client.handlers[name](data)
        ui = self.client.intensifyUI
        ui.Create()
        self.button = ui._control('button_done')
        return ui

    def send(self):
        self.button.click()
        name, request = self.client.sent.pop()
        self.assertEqual(name, cfg.EventServerUpgrade)
        self.server.handlers[name](request)
        return request

    def reply(self):
        name, data = self.server.sent.pop()
        self.client.handlers[name](data)
        return data

    def test_one_press_one_charge_even_with_reentry_and_replays(self):
        ui = self.open()
        self.assertEqual(ui._control('info/chance').text, '100％')
        self.assertEqual(ui._control('info/track/fill').clip, 0.0)
        self.assertEqual(ui._control('info/track/fill').width, 1.0)
        self.assertIn('192', ui._control('info/owned').text)
        self.assertTrue(self.button.swallow and self.button.enabled)
        self.button.click()
        self.button.click()
        self.assertEqual(len(self.client.sent), 1)
        self.assertTrue(self.button.enabled)
        self.assertFalse(ui._ready())
        hint, args = factory.timers.pop(0)
        hint(*args)
        self.assertFalse(self.button.enabled)
        self.assertEqual(ui._control('button_done/caption').text, '§f强化中…')
        request = self.client.sent.pop()[1]
        self.inv.onWrite = lambda slot: self.server.onUpgrade(request) is None
        for _ in range(3):
            self.server.onUpgrade(request)
        self.assertEqual(len(self.server.sent), 1)
        result = self.reply()
        self.assertEqual(ui.infoData['level'], 1)
        self.assertIn('128', ui._control('info/owned').text)
        self.assertEqual(ui._control('button_done/caption').text, '强化')
        self.assertTrue(self.button.enabled)
        self.button.up({})
        self.assertFalse(self.client.sent)
        self.assertEqual(self.inv.writes, [1, 0])
        self.assertEqual(self.slots[10]['count'] + self.slots[35]['count'], 128)
        self.send()
        self.client.onIntensifyResult(result)
        self.assertFalse(ui._ready())
        self.reply()
        self.assertTrue(self.button.enabled)
        self.assertIsNone(self.slots[10])
        self.assertFalse(factory.timers)

    def test_second_press_straddles_reply_but_never_queues_a_release(self):
        self.slots[0]['newItemName'] = cfg.ItemFadeFruit
        ui = self.open()
        self.send()
        oldHint, args = factory.timers[0]
        self.button.down({})
        self.reply()
        self.assertTrue(ui.pressed and ui._ready())
        self.button.up({})
        self.button.up({})
        self.assertEqual(len(self.client.sent), 1)
        oldHint(*args)
        self.assertTrue(self.button.enabled)
        self.assertTrue(ui.waiting)
        self.button.click()
        self.server.onUpgrade(self.client.sent.pop()[1])
        self.reply()
        self.button.up({})
        self.assertFalse(self.client.sent or factory.timers)
        self.assertEqual(self.inv.writes, [1, 0, 10, 0])

    def test_slow_reply_cancels_press_and_repeated_failures_show_stock(self):
        self.slots[0]['userData'] = {upgrade.CHANCE: {'__value__': 0, '__type__': 3}}
        ui = self.open()
        self.send()
        self.button.down({})
        hint, args = factory.timers.pop(0)
        hint(*args)
        self.assertFalse(self.button.enabled or ui.pressed)
        self.reply()
        self.button.up({})
        self.assertFalse(self.client.sent)
        self.assertIn('剩 128 个', ui._control('message').text)
        self.send()
        self.reply()
        self.assertIn('剩 64 个', ui._control('message').text)
        self.assertTrue(self.button.enabled)

    def test_preview_partial_chance_and_empty_stock(self):
        self.slots[0].update(count=8, userData={upgrade.CHANCE: {'__value__': 75, '__type__': 3}})
        self.slots[1:] = [None] * 35
        ui = self.open()
        self.assertEqual(ui._control('info/amount').text, '待强化：8颗')
        self.assertEqual(ui._control('info/cost').text, '需要烈焰粉 × 8')
        self.assertEqual(ui._control('info/track/fill').width, 0.75)
        self.assertIn('§c0', ui._control('info/owned').text)
        self.assertIn('还差 8 个', ui._control('message').text)
        self.send()
        self.reply()
        self.assertFalse(self.inv.writes)
        self.assertIn('不足', ui._control('message').text)
        self.assertNotIn('已消耗', ui._control('message').text)

    def test_missing_stock_display_does_not_mask_success(self):
        ui = self.open()
        def unavailable(kind, withData):
            raise RuntimeError('inventory unavailable')
        self.inv.GetPlayerAllItems = unavailable
        self.send()
        self.reply()
        self.assertEqual(ui._control('info/owned').text, '')
        self.assertIn('强化成功，已消耗 64 个烈焰粉', ui._control('message').text)
        self.assertEqual(ui.infoData['level'], 1)
        self.assertTrue(self.button.enabled)

    def test_cross_slot_failure_charged_once_and_no_cost_if_short(self):
        self.slots[0]['userData'] = {upgrade.CHANCE: {'__value__': 0, '__type__': 3}}
        self.slots[1]['count'] = 7
        self.slots[10]['count'] = 32
        self.slots[35]['userData'] = {'foreign': {'__type__': 1, '__value__': False}}
        original = copy.deepcopy(self.slots)
        ui = self.open()
        request = self.send()
        self.server.onUpgrade(request)
        self.reply()
        self.assertIn('强化失败，已消耗 64 个烈焰粉', ui._control('message').text)
        self.assertEqual(ui._control('info/cost').text, '需要烈焰粉 × 64')
        self.assertEqual(self.slots[0], original[0])
        self.assertEqual(self.slots[35], dict(original[35], count=39))
        self.assertEqual(self.inv.writes, [1, 10, 35])
        self.send()
        self.reply()
        self.assertEqual(self.inv.writes, [1, 10, 35])
        self.assertTrue(self.button.enabled)

    def test_preserve_metadata_and_legacy_levels(self):
        self.slots[0].update(newItemName=cfg.ItemFadeFruit, count=1,
                             extraId='{"level":4,"chance":11,"other":true}',
                             enchantData=[(9, 1)], modEnchantData=[('custom:abc', 7)],
                             customTips=u'果', userData={'other': {'__type__': 1, '__value__': False}})
        original = copy.deepcopy(self.slots[0])
        ui = self.open()
        self.assertEqual(ui.infoData, dict(level=4, chance=100, count=1, itemName=cfg.ItemFadeFruit, powderCount=192))
        self.assertEqual(ui._control('title').text, '强化褪命之果')
        self.assertEqual(ui._control('info/fruit/item').item, (cfg.ItemFadeFruit, 0))
        self.assertEqual(ui._control('info/powder/item').item, (upgrade.POWDER, 0))
        self.assertEqual(ui._control('info/amount').text, '待强化：1颗')
        self.send()
        self.reply()
        self.assertEqual(self.slots[1]['count'], 63)
        self.assertEqual(upgrade.levelAndChance(self.slots[0]), (5, 100))
        self.assertTrue(json.loads(self.slots[0]['extraId'])['other'])
        self.assertEqual(self.slots[0]['customTips'], '果')
        self.assertEqual(self.slots[0]['userData']['other'], original['userData']['other'])
        for key in ('enchantData', 'modEnchantData'):
            self.assertEqual(self.slots[0][key], original[key])

    def test_forged_sender_invalid_stack_and_changed_target(self):
        for count in (0, 65, True, -1, None):
            self.slots[0]['count'] = count
            self.server.onClickHUD({'__id__': 'A'})
            self.assertFalse(self.server.sent)
        self.slots[0]['count'] = 1
        ui = self.open()
        self.button.click()
        request = self.client.sent.pop()[1]
        self.server.onUpgrade(dict(request, playerId='A', __id__='B'))
        self.server.onUpgrade(dict(request, __id__=None))
        self.server.onUpgrade(dict(request, requestId='invalid'))
        self.assertFalse(self.server.sent)
        self.slots[0]['count'] = 64
        self.server.onUpgrade(request)
        self.reply()
        self.assertFalse(self.inv.writes)
        self.assertFalse(self.button.enabled)
        self.assertIsNone(ui.requestId)

    def test_rollback_even_when_native_wrote_then_failed(self):
        for failSlot in (1, 10, 0):
            self.slots[1].update(count=3, extraId='owner', enchantData=[(1, 2)],
                                 userData={'tag': {'__type__': 8, '__value__': '私有'}})
            original = copy.deepcopy(self.slots)
            def fail(slot):
                if slot == failSlot:
                    self.inv.onWrite = None
                    if slot == 10:
                        raise ValueError('write threw after mutation')
                    return False
                return True
            self.inv.onWrite = fail
            ui = self.open()
            self.send()
            self.reply()
            self.assertEqual(original, self.slots)
            self.assertFalse(self.button.enabled)
            ui.Destroy()

    def test_bad_readback_and_concurrent_change(self):
        original = copy.deepcopy(self.slots)
        def mismatch(slot):
            if slot == 0:
                self.slots[0] = original[0]
                self.slots[1] = {'newItemName': 'minecraft:stone', 'count': 32}
            return True
        self.inv.onWrite = mismatch
        self.open()
        self.send()
        data = self.reply()
        self.assertIn('恢复异常', data['msg'])
        self.assertEqual(self.slots[1]['newItemName'], 'minecraft:stone')
        self.assertEqual(self.slots[10:], original[10:])

    def test_silent_fruit_write_failure_restores_powder(self):
        original = copy.deepcopy(self.slots)
        def ignoreFruit(slot):
            if slot == 0:
                self.slots[0] = original[0]
            return True
        self.inv.onWrite = ignoreFruit
        self.open()
        self.send()
        data = self.reply()
        self.assertNotIn('nextRequestId', data)
        self.assertIn('中止', data['msg'])
        self.assertEqual(self.slots, original)

    def test_session_revoked_during_first_write(self):
        original = copy.deepcopy(self.slots)
        def disconnect(slot):
            self.inv.onWrite = None
            self.server.onPlayerUnavailable({'id': 'A'})
            return True
        self.inv.onWrite = disconnect
        self.open()
        self.send()
        self.assertEqual(self.slots, original)
        self.assertFalse(self.server.sent)

    def test_use_event_reopen_rejects_old_messages(self):
        first = self.open()
        self.button.click()
        old = self.client.sent.pop()[1]
        event = {'playerId': 'A', 'itemDict': self.slots[0]}
        self.server.onTryUseItem(event)
        self.assertTrue(event['cancel'])
        self.reply()
        self.assertIs(self.client.intensifyUI, first)
        self.assertNotEqual(first.sessionId, old['sessionId'])
        self.server.onUpgrade(old)
        self.assertFalse(self.inv.writes)
        self.assertEqual(len(factory.timers), 0)
        self.send()
        self.reply()
        self.assertEqual(self.inv.writes, [1, 0])

    def test_cover_close_reopen_and_timeout(self):
        ui = self.open()
        self.button.down({})
        self.button.cancel({})
        self.button.up({})
        self.assertFalse(self.client.sent)
        self.send()
        ui.OnDeactive()
        self.reply()
        ui.OnActive()
        self.assertTrue(self.button.enabled)
        self.button.click()
        pending = self.client.sent.pop()[1]
        oldTimer, args = factory.timers[0]
        closeButton = ui._control('button_close')
        self.assertTrue(closeButton.swallow)
        closeButton.up({})
        close = self.client.sent.pop()[1]
        self.server.onCloseIntensify(close)
        self.assertFalse(factory.timers)
        self.server.onUpgrade(pending)
        self.assertFalse(self.server.sent)
        new = self.open()
        self.server.onCloseIntensify(close)
        self.button.click()
        oldTimer(*args)
        self.client.onIntensifyResult(dict(pending, msg='old'))
        self.assertTrue(new.waiting)
        timer, args = factory.timers.pop()
        timer(*args)
        self.assertFalse(new.waiting or self.button.enabled)
        self.assertEqual(new._control('button_done/caption').text, '§f已失效')
        self.assertIn('未收到', new._control('message').text)
        new.onButtonCloseTouch({})
        self.assertIsNone(self.client.intensifyUI)

    def test_switch_slot_dimension_or_disconnect(self):
        for event in ('DelServerPlayerEvent', 'MobDieEvent', 'DimensionChangeServerEvent'):
            ui = self.open()
            self.server.handlers[event]({'id': 'A', 'playerId': 'A'})
            self.send()
            self.assertFalse(self.inv.writes)
            ui.Destroy()
        self.open()
        self.inv.selected = 2
        self.slots[2] = copy.deepcopy(self.slots[0])
        self.send()
        self.assertFalse(self.inv.writes)


if __name__ == '__main__':
    unittest.main()
