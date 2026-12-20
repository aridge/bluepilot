import ast
import unittest
from pathlib import Path

_PLANNERD = Path(__file__).resolve().parents[4] / "openpilot/selfdrive/controls/plannerd.py"


class TestPlannerdV1G2Subscription(unittest.TestCase):
  def test_subscribes_v1g2_state_and_ignores_when_absent(self):
    tree = ast.parse(_PLANNERD.read_text(encoding="utf-8"))
    ignore_services: list[str] = []
    submaster_services: list[str] = []
    for node in ast.walk(tree):
      if isinstance(node, ast.Assign):
        for target in node.targets:
          if isinstance(target, ast.Name) and target.id == "ignore_services" and isinstance(node.value, ast.List):
            ignore_services = [elt.value for elt in node.value.elts if isinstance(elt, ast.Constant)]
      if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "SubMaster":
        if node.args and isinstance(node.args[0], ast.List):
          submaster_services = [elt.value for elt in node.args[0].elts if isinstance(elt, ast.Constant)]
    self.assertIn("v1G2StateBP", ignore_services)
    self.assertIn("v1G2StateBP", submaster_services)