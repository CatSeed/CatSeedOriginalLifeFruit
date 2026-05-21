# -*- coding: utf-8 -*-

import mod.client.extraClientApi as clientApi
from originalLifeFruitScripts import modCommon
from originalLifeFruitScripts.modClient.ui.IntensifyUI import IntensifyUI

SystemName = clientApi.GetEngineSystemName()
Namespace = clientApi.GetEngineNamespace()


# 客户端系统
class OriginalLifeFruitClientSystem(clientApi.GetClientSystemCls(), object):

    # 初始化
    def __init__(self, namespace, systemName):
        super(OriginalLifeFruitClientSystem, self).__init__(namespace, systemName)
        self.ListenForEvent(modCommon.ModName, modCommon.ModServerSystemName, modCommon.EventClientOpenIntensifyUI, self, self.onOpenIntensifyUI)
        self.ListenForEvent(Namespace, SystemName, "UiInitFinished", self, self.onUiInit)

    @staticmethod
    def onUiInit(_):
        # 注册UI
        clientApi.RegisterUI(modCommon.ModName, "OriginalLifeFruitIntensifyUI", "originalLifeFruitScripts.modClient.ui.IntensifyUI.IntensifyUI", "OriginalLifeFruitIntensifyUI.main")

    @staticmethod
    def onOpenIntensifyUI(eventData):
        clientApi.PushScreen(modCommon.ModName, "OriginalLifeFruitIntensifyUI")
        uiNode = clientApi.GetUI(modCommon.ModName, "OriginalLifeFruitIntensifyUI")
        if isinstance(uiNode, IntensifyUI):
            uiNode.onGetUIData(eventData)
