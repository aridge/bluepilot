"""V1G2 settings for comma four (MICI)."""
from openpilot.selfdrive.ui.bp.mici.widgets.button_bp import BigParamControlBP
from openpilot.system.ui.widgets.scroller import Scroller


class V1G2LayoutMici(Scroller):
  def __init__(self):
    super().__init__()
    keys = (
      ("V1G2Enabled", "V1G2 enabled"),
      ("V1G2Jbv1ProxyEnabled", "JBV1 proxy"),
      ("V1G2AutoMuteEnabled", "auto mute"),
      ("V1G2SpeedDropEnabled", "speed drop"),
      ("V1G2SpeedDropKaEnabled", "Ka slowdown"),
      ("V1G2SpeedDropLaserEnabled", "laser slowdown"),
      ("V1G2ShowHudOverlay", "HUD overlay"),
    )
    for key, label in keys:
      self.add_widget(BigParamControlBP(label, key))