import unittest
from importlib.util import find_spec


class ImportTests(unittest.TestCase):
  def test_package_and_cli_import(self):
    import trainercast
    import trainercast.cli

    self.assertTrue(trainercast.__version__)

  @unittest.skipIf(find_spec("serial") is None or find_spec("usb") is None, "ANT dependencies are not installed")
  def test_ant_transport_import(self):
    import trainercast.ant_transport

  def test_ble_transport_import(self):
    import trainercast.ble_transport


if __name__ == "__main__":
  unittest.main()
