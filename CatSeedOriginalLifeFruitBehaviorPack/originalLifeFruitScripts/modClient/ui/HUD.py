# -*- coding: utf-8 -*-
import mod.client.extraClientApi as clientApi
from originalLifeFruitScripts import modCommon

ScreenNode = clientApi.GetScreenNodeCls()


class HUD(ScreenNode):
    def __init__(self, namespace, name, param):
        super(HUD, self).__init__(namespace, name, param)
        self.client = clientApi.GetSystem(modCommon.ModName, modCommon.ModClientSystemName)
        self.factory = clientApi.GetEngineCompFactory()
        self.enum = clientApi.GetMinecraftEnum()
        self.fruitName = None
        self.mouse = None
        self.pressed = False

    def Create(self):
        self.SetScreenVisible(False)
        button = self.GetBaseUIControl('/button_open').asButton()
        button.AddTouchEventParams({'isSwallow': True})
        button.SetButtonTouchDownCallback(self.onButtonDown)
        button.SetButtonTouchCancelCallback(self.onButtonCancel)
        button.SetButtonTouchUpCallback(self.onButtonOpenTouch)
        self.client.hud = self

    def _heldFruit(self):
        playerId = clientApi.GetLocalPlayerId()
        if not playerId or self.client.intensifyUI is not None or not self.factory.CreatePlayer(playerId).isSneaking():
            return None
        if clientApi.GetTopUI() != 'hud_screen':
            return None
        item = self.factory.CreateItem(playerId).GetPlayerItem(self.enum.ItemPosType.CARRIED, 0, False)
        name = item.get('newItemName') if item else None
        return name if name in modCommon.Fruits else None

    def refresh(self):
        name = self._heldFruit()
        if name != self.fruitName:
            self.pressed = False
            if name:
                self.GetBaseUIControl('/button_open/fruit').asItemRenderer().SetUiItem(name, 0)
            self.SetScreenVisible(bool(name))
            self.fruitName = name
        if name:
            view = self.factory.CreatePlayerView(clientApi.GetLevelId())
            mouse = view.GetToggleOption(self.enum.OptionId.INPUT_MODE) == self.enum.InputMode.Mouse
            if mouse != self.mouse:
                self.GetBaseUIControl('/button_open/caption').asLabel().SetText('右键强化' if mouse else '强化果实')
                self.mouse = mouse

    def onButtonDown(self, _):
        self.pressed = bool(self.fruitName) and self.fruitName == self._heldFruit()

    def onButtonCancel(self, _):
        self.pressed = False

    def onButtonOpenTouch(self, _):
        pressed = self.pressed
        self.pressed = False
        if pressed and self.fruitName and self.fruitName == self._heldFruit():
            self.client.NotifyToServer(modCommon.EventClientClickHUD, {})

    def Destroy(self):
        self.pressed = False
        if self.client.hud is self:
            self.client.hud = None
