# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi
from mod.client.ui.screenNode import ScreenNode
from originalLifeFruitScripts import modCommon

ViewBinder = clientApi.GetViewBinderCls()

class IntensifyUI(ScreenNode):
    def __init__(self, namespace, name, param):
        super(IntensifyUI, self).__init__(namespace, name, param)
        self.pathButtonDone = '/panel/button_done'
        self.pathButtonClose = '/panel/button_close'
        self.pathLabelInfo = '/panel/label_info'
        self.pathLabelMessage = '/panel/label_message'
        self.client = clientApi.GetSystem(modCommon.ModName, modCommon.ModClientSystemName)
        self.slot = None
        self.waitingToDie = False
        self.infoData = None
        self.isCreated = False
        self.tips = []

    def Create(self):
        self.isCreated = True
        self.client.ListenForEvent(modCommon.ModName, modCommon.ModServerSystemName, 'EventClientIntensifyResult', self, self.onIntensifyResult)
        if self.infoData is not None:
            self.setInfoText(self.infoData)

    def Update(self):
        if self.waitingToDie:
            uiNode = clientApi.GetTopUINode()
            if isinstance(uiNode, IntensifyUI):
                clientApi.PopScreen()
                self.waitingToDie = False

    def onGetUIData(self, event):
        self.slot = event.get('slot')
        self.infoData = event.get('infoData', {})
        if self.isCreated:
            self.setInfoText(self.infoData)

    def onIntensifyResult(self, eventData):
        if not self.isCreated: return
        msg = eventData.get('msg', '')
        self.tips.append({'text': msg})
        if len(self.tips) > 5:
            self.tips.pop(0)
        self._renderTips()
        # Optionally update level and chance if success
        newLevel = eventData.get('level')
        newChance = eventData.get('chance')
        if self.infoData is not None:
            if newLevel is not None:
                self.infoData['level'] = newLevel
            if newChance is not None:
                self.infoData['chance'] = newChance
            if newLevel is not None or newChance is not None:
                self.setInfoText(self.infoData)

    def _renderTips(self):
        uiControl = self.GetBaseUIControl(self.pathLabelMessage)
        if uiControl:
            text = '\n'.join([t['text'] for t in self.tips[::-1]])
            uiControl.asLabel().SetText(text)

    def setInfoText(self, infoData):
        if not infoData:
            self.GetBaseUIControl(self.pathLabelInfo).asLabel().SetText('')
            return

        level = infoData.get('level', 0)
        count = infoData.get('count', 1)
        chance = infoData.get('chance', 100)

        formatText = "§6当前生命果等级 §b{level}§6".format(level=level)
        formatText += "\n§6强化所需材料:"
        formatText += "\n§b烈焰粉§6×§e{count}".format(count=count)
        formatText += "\n§6成功几率§e{chance}％".format(chance=chance)
        
        self.GetBaseUIControl(self.pathLabelInfo).asLabel().SetText(formatText)

    @ViewBinder.binding(ViewBinder.BF_ButtonClickUp, '#onButtonDoneTouch')
    def onButtonDoneTouch(self, _):
        if self.slot is None:
            return
        # 通知服务端尝试强化
        playerId = clientApi.GetLocalPlayerId()
        self.client.NotifyToServer(modCommon.EventServerUpgrade, {'playerId': playerId, 'slot': self.slot})
        # UI 不再自动关闭

    @ViewBinder.binding(ViewBinder.BF_ButtonClickUp, '#onButtonCloseTouch')
    def onButtonCloseTouch(self, _):
        self.closeUI()

    def closeUI(self):
        self.client.UnListenForEvent(modCommon.ModName, modCommon.ModServerSystemName, 'EventClientIntensifyResult', self, self.onIntensifyResult)
        self.waitingToDie = True

    def OnDeactive(self):
        self.client.UnListenForEvent(modCommon.ModName, modCommon.ModServerSystemName, 'EventClientIntensifyResult', self, self.onIntensifyResult)
        self.waitingToDie = True
