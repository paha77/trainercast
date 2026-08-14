import unittest

from trainercast import ble_transport as ble
from trainercast.cli import BroadcastState, CONTROLS, METRICS, TerminalDashboard, apply_key
from trainercast.rider_profile import RiderProfile, RiderProfileConfig


class RiderProfileTests(unittest.TestCase):
  def profile(self):
    return RiderProfile(
      RiderProfileConfig(
        power_response_seconds=0.25,
        cadence_response_seconds=0.25,
        heart_rate_response_seconds=0.25,
        power_variability_watts=0.0,
        cadence_variability_rpm=0.0,
        heart_rate_variability_bpm=0.0,
      ),
      seed=1,
    )

  def updated_state(self, grade):
    state = BroadcastState()
    state.actual_grade = grade
    self.profile().update(state, now=1000.0)
    return state

  def test_default_profile_responds_to_terrain(self):
    flat = self.updated_state(0.0)
    climb = self.updated_state(6.0)
    descent = self.updated_state(-6.0)

    self.assertGreater(climb.power, flat.power)
    self.assertLess(climb.cadence, flat.cadence)
    self.assertGreater(climb.heart_rate, flat.heart_rate)
    self.assertLess(descent.power, flat.power)
    self.assertLess(descent.heart_rate, flat.heart_rate)

  def test_keyboard_controls_adjust_targets(self):
    state = BroadcastState()
    apply_key(state, "q")
    apply_key(state, "w")
    apply_key(state, "e")
    apply_key(state, "t")

    self.assertEqual(state.target_power, 151)
    self.assertEqual(state.target_cadence, 91)
    self.assertEqual(state.target_heart_rate, 121)
    self.assertEqual(state.resistance, 1)
    self.assertEqual(state.power, 150)
    self.assertEqual(state.cadence, 90)
    self.assertEqual(state.heart_rate, 120)

  def test_dashboard_displays_actual_and_target_values(self):
    state = BroadcastState()
    state.power = 148
    state.target_power = 151
    state.cadence = 88
    state.target_cadence = 91

    dashboard = TerminalDashboard(METRICS, CONTROLS, enabled=True)
    lines = dashboard.build_lines(state, 7, 120)
    output = "\n".join(lines)

    self.assertIn("actual 148 W", output)
    self.assertIn("target 151 W", output)
    self.assertIn("actual 88 rpm", output)
    self.assertIn("target 91 rpm", output)
    self.assertIn("actual 0 %", output)
    self.assertNotIn("target 0 %", output)


class BluetoothGradeTests(unittest.TestCase):
  def test_simulation_parameters_store_actual_grade(self):
    server = ble.BlueZServer("TrainerCast", "/org/bluez/hci0")
    state = BroadcastState()
    server.current_state = state
    server.control_acquired = True

    response = server.handle_control_point_write(bytes([
      ble.FTMS_SET_INDOOR_BIKE_SIMULATION_PARAMETERS,
      0x00,
      0x00,
      0x71,
      0x02,
      0x28,
      0x50,
    ]))

    self.assertEqual(
      response,
      bytes([
        ble.FTMS_RESPONSE_CODE,
        ble.FTMS_SET_INDOOR_BIKE_SIMULATION_PARAMETERS,
        ble.FTMS_SUCCESS,
      ]),
    )
    self.assertAlmostEqual(state.actual_grade, 6.25)
    self.assertEqual(state.resistance, 6)


if __name__ == "__main__":
  unittest.main()
