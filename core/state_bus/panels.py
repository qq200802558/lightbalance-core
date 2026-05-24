"""面板注册 — 管理 UI 面板的显隐与布局"""
from .store import StateStore
from .models import Panel, to_dict


class PanelRegistry:
    def __init__(self, store: StateStore):
        self._store = store

    def register(self, panel: Panel):
        panels = self._store.load("panels", [])
        # 不重复注册
        for p in panels:
            if p["id"] == panel.id:
                return
        panels.append(to_dict(panel))
        self._store.save("panels", panels)

    def list_all(self) -> list[Panel]:
        data = self._store.load("panels", [])
        return [Panel(**p) for p in data]

    def get(self, panel_id: str) -> Panel | None:
        for p in self.list_all():
            if p.id == panel_id:
                return p
        return None

    def set_visible(self, panel_id: str, visible: bool):
        panels = self._store.load("panels", [])
        for p in panels:
            if p["id"] == panel_id:
                p["visible"] = visible
                self._store.save("panels", panels)
                return

    def set_collapsed(self, panel_id: str, collapsed: bool):
        panels = self._store.load("panels", [])
        for p in panels:
            if p["id"] == panel_id:
                p["collapsed"] = collapsed
                self._store.save("panels", panels)
                return
