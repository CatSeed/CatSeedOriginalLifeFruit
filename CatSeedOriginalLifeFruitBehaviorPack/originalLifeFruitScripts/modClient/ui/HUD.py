# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi
from originalLifeFruitScripts import modCommon
ViewBinder = clientApi.GetViewBinderCls()
ScreenNode = clientApi.GetScreenNodeCls()

class HUD(ScreenNode):
    def __init__(self, namespace, name, param):
        super(HUD, self).__init__(namespace, name, param)
        self.client = clientApi.GetSystem(modCommon.ModName, modCommon.ModClientSystemName)

    @ViewBinder.binding(ViewBinder.BF_ButtonClickUp, '#button_open')
    def onButtonOpenTouch(self, _):
        if self.client.intensifyUI is None:
            self.client.NotifyToServer(modCommon.EventClientClickHUD, {})
