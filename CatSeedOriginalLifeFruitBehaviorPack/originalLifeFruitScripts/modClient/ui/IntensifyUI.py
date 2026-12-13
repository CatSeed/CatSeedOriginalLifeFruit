# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi
from mod.client.ui.screenNode import ScreenNode
from originalLifeFruitScripts import modCommon

ViewBinder = clientApi.GetViewBinderCls()
# common.base_screen 把内容放入安全区，遮暗层独立覆盖全屏。
PANEL = ('/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix'
         '/safezone_screen_panel/root_screen_panel/panel/')


class IntensifyUI(ScreenNode):
    def __init__(self, namespace, name, param):
        super(IntensifyUI, self).__init__(namespace, name, param)
        self.client = clientApi.GetSystem(modCommon.ModName, modCommon.ModClientSystemName)
        self.game = clientApi.GetEngineCompFactory().CreateGame(clientApi.GetLevelId())
        self.sessionId = None
        self.requestId = None
        self.infoData = None
        self.message = ''
        self.fruitName = None
        self.created = False
        self.active = True
        self.closing = False
        self.pressed = False
        self.touchEnabled = None
        self.waiting = False
        self.waitHint = None
        self.timeout = None

    def _control(self, name):
        return self.GetBaseUIControl(PANEL + name)

    def _label(self, name, text):
        self._control(name).asLabel().SetText(text)

    def Create(self):
        self.created = True
        button = self._control('button_done').asButton()
        button.AddTouchEventParams({'isSwallow': True})
        button.SetButtonTouchDownCallback(self.onButtonDown)
        button.SetButtonTouchCancelCallback(self.onButtonCancel)
        button.SetButtonTouchUpCallback(self.onButtonDoneTouch)
        close = self._control('button_close').asButton()
        close.AddTouchEventParams({'isSwallow': True})
        close.SetButtonTouchUpCallback(self.onButtonCloseTouch)
        self._control('info/powder/item').asItemRenderer().SetUiItem(modCommon.ItemPowder, 0)
        # 九宫格纹理按原图像素裁剪会高估低概率。固定左端，按轨道宽度绘制。
        fill = self._control('info/track/fill')
        fill.SetAnchorFrom('top_left')
        fill.SetAnchorTo('top_left')
        fill.asImage().SetSpriteClipRatio(0.0)
        self._render()

    def onGetUIData(self, event):
        if self.closing:
            return
        self.pressed = False
        self._stopWaiting()
        self.sessionId = event['sessionId']
        self.requestId = event['requestId']
        self.infoData = event['infoData']
        self.message = ''
        self._render()

    def _ready(self):
        return self.created and self.active and not self.closing and not self.waiting and bool(self.requestId)

    def _render(self):
        if not self.created or not self.active or self.closing:
            return
        # 快速回包时保持原生按钮的按压状态，避免打断下一次触摸。
        if self.waiting and self.waitHint is not None:
            return
        enabled = self._ready()
        if self.touchEnabled != enabled:
            self._control('button_done').SetTouchEnable(enabled)
            self.touchEnabled = enabled
        if not self.infoData:
            return
        if self.waiting:
            self._label('button_done/caption', '§f强化中…')
            self._label('message', '正在强化，请稍候')
            return

        data = self.infoData
        if self.fruitName != data['itemName']:
            self.fruitName = data['itemName']
            self._control('info/fruit/item').asItemRenderer().SetUiItem(self.fruitName, 0)
            item = clientApi.GetEngineCompFactory().CreateItem(clientApi.GetLevelId())
            name = (item.GetItemBasicInfo(self.fruitName, 0) or {}).get('itemName')
            if isinstance(name, unicode):
                name = name.encode('utf-8')
            self._label('title', '强化%s' % name if name else '果实强化')

        count, level, chance = data['count'], data['level'], data['chance']
        owned = data.get('powderCount')
        self._label('info/amount', '待强化：%d颗' % count)
        levelText = '等级 %d → §a%d' % (level, level + 1) if level < 10000 else '等级 %d' % level
        self._label('info/level', levelText)
        self._label('info/cost', '需要烈焰粉 × %d' % count)
        self._label('info/chance', '%d％' % chance)
        self._control('info/track/fill').SetFullSize('x', {'followType': 'parent', 'relativeValue': chance / 100.0})
        hint = '每颗果实消耗 1 个烈焰粉' if chance == 100 else '强化失败也会消耗烈焰粉'
        stock = ''
        if owned is not None:
            color = '§a' if owned >= count else '§c'
            stock = '持有 %s%d§f 个' % (color, owned)
            if owned < count:
                hint = '§4烈焰粉不足，还差 %d 个' % (count - owned)
        self._label('info/owned', stock)
        self._label('button_done/caption', '强化' if self.requestId else '§f已失效')
        self._label('message', self.message or hint)

    def onButtonDown(self, _):
        # 新的一次按下可以跨过上一笔回包，是否提交只在松手时判断。
        self.pressed = self.active and not self.closing and self.touchEnabled

    def onButtonCancel(self, _):
        self.pressed = False

    def onButtonDoneTouch(self, _):
        # 即使服务器立即回包，同一次按下也只能接受一次抬起。
        pressed = self.pressed
        self.pressed = False
        if not pressed or not self._ready() or clientApi.GetTopUINode() is not self:
            return
        self.waiting = True
        self.waitHint = self.game.AddTimer(0.15, self._showWaiting, self.sessionId, self.requestId)
        self.timeout = self.game.AddTimer(8.0, self._onTimeout, self.sessionId, self.requestId)
        self.client.NotifyToServer(modCommon.EventServerUpgrade, {
            'sessionId': self.sessionId, 'requestId': self.requestId
        })

    def _pending(self, sessionId, requestId):
        return self.waiting and sessionId == self.sessionId and requestId == self.requestId

    def _showWaiting(self, sessionId, requestId):
        if self._pending(sessionId, requestId):
            self.waitHint = None
            self.pressed = False
            self._render()

    def _stopWaiting(self):
        self.waiting = False
        if self.waitHint is not None:
            self.game.CancelTimer(self.waitHint)
            self.waitHint = None
        if self.timeout is not None:
            self.game.CancelTimer(self.timeout)
            self.timeout = None

    def _onTimeout(self, sessionId, requestId):
        if self._pending(sessionId, requestId):
            self.timeout = None
            self._endSession()
            self.message = '§4未收到结果，请核对背包后重开'
            self._render()

    def onIntensifyResult(self, event):
        if not self._pending(event.get('sessionId'), event.get('requestId')):
            return
        self._stopWaiting()
        self.requestId = event.get('nextRequestId')
        self.infoData = event.get('infoData', self.infoData)
        self.message = event['msg']
        if isinstance(self.message, unicode):
            self.message = self.message.encode('utf-8')
        owned = self.infoData.get('powderCount')
        if self.requestId and owned is not None:
            self.message += '（剩 %d 个）' % owned
        self._render()

    def _endSession(self):
        self.pressed = False
        self._stopWaiting()
        self.requestId = None
        if self.sessionId is not None:
            sessionId = self.sessionId
            self.sessionId = None
            self.client.NotifyToServer(modCommon.EventServerCloseIntensify, {'sessionId': sessionId})

    @ViewBinder.binding(ViewBinder.BF_ButtonClickUp, '#OriginalLifeFruitIntensifyUI.close')
    def onButtonCloseTouch(self, _):
        if not self.closing and clientApi.GetTopUINode() is self:
            self.closing = True
            if clientApi.PopScreen() is False:
                self.closing = False
                self._render()
            else:
                self._endSession()

    def OnDeactive(self):
        self.active = False
        self.pressed = False

    def OnActive(self):
        self.active = True
        self._render()

    def Destroy(self):
        self.closing = True
        self.created = False
        self._endSession()
        if self.client.intensifyUI is self:
            self.client.intensifyUI = None
