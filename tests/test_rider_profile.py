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

  def test_default_profile_generates_irregular_real_world_power_variation(self):
    state = BroadcastState()
    profile = RiderProfile(seed=7)
    samples = []

    for index in range(800):
      profile.update(state, now=1000.0 + index * 0.25)
      if index > 40 and index % 4 == 0:
        samples.append((state.power, state.cadence, state.heart_rate))

    power_deltas = [
      abs(next_sample[0] - sample[0])
      for sample, next_sample in zip(samples, samples[1:])
    ]
    cadence_deltas = [
      abs(next_sample[1] - sample[1])
      for sample, next_sample in zip(samples, samples[1:])
    ]
    heart_rate_deltas = [
      abs(next_sample[2] - sample[2])
      for sample, next_sample in zip(samples, samples[1:])
    ]

    self.assertGreater(sum(power_deltas) / len(power_deltas), 10)
    self.assertGreater(sorted(power_deltas)[int(len(power_deltas) * 0.95)], 25)
    self.assertLess(sum(cadence_deltas) / len(cadence_deltas), 2)
    self.assertLess(sum(heart_rate_deltas) / len(heart_rate_deltas), 2)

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

  def test_dashboard_samples_resistance_profile(self):
    state = BroadcastState()
    state.resistance = 3
    dashboard = TerminalDashboard(METRICS, CONTROLS, enabled=True)

    dashboard.sample_resistance(state, now=1000.0)
    dashboard.sample_resistance(state, now=1001.0)

    state.resistance = 8
    dashboard.sample_resistance(state, now=1002.0)

    self.assertEqual(dashboard.resistance_samples, [3, 3, 8])

  def test_dashboard_renders_resistance_graph_when_rows_are_available(self):
    state = BroadcastState()
    state.resistance = 8
    dashboard = TerminalDashboard(METRICS, CONTROLS, enabled=True)
    dashboard.resistance_samples = [0, 4, 2, 8]

    lines = dashboard.build_lines(state, 7, 100, rows=32)
    output = "\n".join(lines)

    self.assertIn("Resistance profile:", output)
    self.assertIn("current   8%", output)
    self.assertNotIn("Elevation profile:", output)


class BluetoothGradeTests(unittest.TestCase):
  def test_ftms_features_advertise_supported_grade_controls(self):
    value = ble.fitness_machine_feature_value()
    target_setting_features = int.from_bytes(value[4:8], byteorder="little", signed=False)

    self.assertTrue(target_setting_features & (1 << 1))
    self.assertTrue(target_setting_features & (1 << 2))
    self.assertTrue(target_setting_features & (1 << 3))
    self.assertTrue(target_setting_features & (1 << 12))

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

  def test_simulation_parameters_keep_raw_grade_and_resistance_consistent(self):
    server = ble.BlueZServer("TrainerCast", "/org/bluez/hci0")
    state = BroadcastState()
    server.current_state = state
    server.control_acquired = True

    server.handle_control_point_write(bytes([
      ble.FTMS_SET_INDOOR_BIKE_SIMULATION_PARAMETERS,
      0x00,
      0x00,
      0x5e,
      0x01,
      0x28,
      0x50,
    ]))

    self.assertAlmostEqual(state.actual_grade, 3.5)
    self.assertEqual(state.resistance, 4)
    self.assertIn("resistance 4%", state.app_command_value)
    self.assertNotIn("grade", state.app_command_value)

  def test_simulation_parameters_keep_raw_descent_resistance_consistent(self):
    server = ble.BlueZServer("TrainerCast", "/org/bluez/hci0")
    state = BroadcastState()
    server.current_state = state
    server.control_acquired = True

    server.handle_control_point_write(bytes([
      ble.FTMS_SET_INDOOR_BIKE_SIMULATION_PARAMETERS,
      0x00,
      0x00,
      0x88,
      0xff,
      0x28,
      0x50,
    ]))

    self.assertAlmostEqual(state.actual_grade, -1.2)
    self.assertEqual(state.resistance, 0)
    self.assertIn("resistance 0%", state.app_command_value)
    self.assertNotIn("grade", state.app_command_value)


if __name__ == "__main__":
  unittest.main()
