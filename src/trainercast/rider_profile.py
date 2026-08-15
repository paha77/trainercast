import math
import random
import time
from dataclasses import dataclass


def clamp(value, low, high):
  return max(low, min(high, value))


def approach(current, target, rate):
  return current + (target - current) * clamp(rate, 0.0, 1.0)


@dataclass(frozen=True)
class RiderProfileConfig:
  name: str = "default-average-rider"
  ftp_watts: int = 220
  resting_heart_rate: int = 60
  threshold_heart_rate: int = 172
  max_heart_rate: int = 188
  power_response_seconds: float = 4.0
  cadence_response_seconds: float = 5.0
  heart_rate_response_seconds: float = 42.0
  power_variability_watts: float = 18.0
  cadence_variability_rpm: float = 2.2
  heart_rate_variability_bpm: float = 2.0


DEFAULT_RIDER_PROFILE = RiderProfileConfig()


class RiderProfile:
  def __init__(self, config=DEFAULT_RIDER_PROFILE, seed=None):
    self.config = config
    self.random = random.Random(seed)
    self.last_update_at = None
    self.modeled_power = None
    self.modeled_cadence = None
    self.modeled_heart_rate = None
    self.power_drift = 0.0
    self.cadence_drift = 0.0
    self.heart_rate_drift = 0.0
    self.power_surge = 0.0
    self.cadence_step = 0.0
    self.heart_rate_step = 0.0

  def update(self, state, now=None):
    now = time.time() if now is None else now
    dt = 0.25 if self.last_update_at is None else max(0.05, now - self.last_update_at)
    self.last_update_at = now

    grade = float(getattr(state, "actual_grade", 0.0))
    target_power = getattr(state, "target_power", state.power)
    target_cadence = getattr(state, "target_cadence", state.cadence)

    terrain_power = self.terrain_power_bias(grade)
    terrain_cadence = self.terrain_cadence_bias(grade)
    physiological_power = clamp(target_power + terrain_power, 0, 4093)
    physiological_cadence = clamp(target_cadence + terrain_cadence, 0, 253)
    target_heart_rate = getattr(state, "target_heart_rate", state.heart_rate)
    manual_heart_rate_bias = target_heart_rate - 120
    physiological_heart_rate = clamp(
      self.heart_rate_target(physiological_power, grade) + manual_heart_rate_bias,
      self.config.resting_heart_rate,
      self.config.max_heart_rate,
    )

    power_rate = dt / max(dt, self.config.power_response_seconds)
    cadence_rate = dt / max(dt, self.config.cadence_response_seconds)
    heart_rate_rate = dt / max(dt, self.config.heart_rate_response_seconds)

    if self.modeled_power is None:
      self.modeled_power = state.power
      self.modeled_cadence = state.cadence
      self.modeled_heart_rate = state.heart_rate

    self.modeled_power = approach(self.modeled_power, physiological_power, power_rate)
    self.modeled_cadence = approach(self.modeled_cadence, physiological_cadence, cadence_rate)
    self.modeled_heart_rate = approach(
      self.modeled_heart_rate,
      physiological_heart_rate,
      heart_rate_rate,
    )

    state.power = int(round(clamp(self.modeled_power + self.power_variation(dt), 0, 4093)))
    state.cadence = int(round(clamp(
      self.modeled_cadence + self.cadence_variation(dt),
      0,
      253,
    )))
    state.heart_rate = int(round(clamp(
      self.modeled_heart_rate + self.heart_rate_variation(dt),
      0,
      255,
    )))

  def terrain_power_bias(self, grade):
    if grade > 0:
      return min(85.0, grade * 5.5)
    if grade < -2.0:
      return max(-90.0, grade * 9.0)
    if grade < 0:
      return grade * 3.0
    return 0.0

  def terrain_cadence_bias(self, grade):
    if grade > 0:
      return -min(18.0, grade * 1.8)
    if grade < -3.0:
      return -min(16.0, abs(grade) * 1.6)
    if grade < 0:
      return min(5.0, abs(grade) * 1.2)
    return 0.0

  def heart_rate_target(self, power, grade):
    config = self.config
    ftp_ratio = clamp(power / float(config.ftp_watts), 0.0, 1.4)
    climb_load = max(0.0, grade) * 0.015
    descent_recovery = min(0.18, abs(min(0.0, grade)) * 0.018)
    effort = clamp(ftp_ratio + climb_load - descent_recovery, 0.0, 1.35)
    reserve = config.threshold_heart_rate - config.resting_heart_rate
    target = config.resting_heart_rate + reserve * (effort ** 1.25)
    return clamp(target, config.resting_heart_rate, config.max_heart_rate)

  def power_variation(self, dt):
    variability = self.config.power_variability_watts
    if variability <= 0:
      return 0.0

    self.power_drift = self.noise_drift(
      self.power_drift,
      dt,
      mean_reversion_seconds=9.0,
      step_stddev=variability * 1.35,
      limit=variability * 1.8,
    )
    self.power_surge *= math.exp(-dt / 1.6)
    if self.random.random() < min(0.55, dt * 0.28):
      self.power_surge += self.random.gauss(0.0, variability * 1.25)
      self.power_surge = clamp(self.power_surge, -variability * 3.5, variability * 3.5)

    pedal_scatter = self.random.gauss(0.0, variability * 0.45)
    return self.power_drift + self.power_surge + pedal_scatter

  def cadence_variation(self, dt):
    variability = self.config.cadence_variability_rpm
    if variability <= 0:
      return 0.0

    self.cadence_drift = self.noise_drift(
      self.cadence_drift,
      dt,
      mean_reversion_seconds=18.0,
      step_stddev=variability * 0.35,
      limit=variability * 1.6,
    )
    self.cadence_step *= math.exp(-dt / 3.5)
    if self.random.random() < min(0.18, dt * 0.045):
      self.cadence_step += self.random.choice((-1.0, 1.0)) * self.random.uniform(0.8, 2.4)
      self.cadence_step = clamp(self.cadence_step, -variability * 2.2, variability * 2.2)

    jitter = self.random.gauss(0.0, variability * 0.12)
    return self.cadence_drift + self.cadence_step + jitter

  def heart_rate_variation(self, dt):
    variability = self.config.heart_rate_variability_bpm
    if variability <= 0:
      return 0.0

    self.heart_rate_drift = self.noise_drift(
      self.heart_rate_drift,
      dt,
      mean_reversion_seconds=28.0,
      step_stddev=variability * 0.22,
      limit=variability * 1.7,
    )
    self.heart_rate_step *= math.exp(-dt / 8.0)
    if self.random.random() < min(0.12, dt * 0.025):
      self.heart_rate_step += self.random.choice((-1.0, 1.0)) * self.random.uniform(0.6, 1.8)
      self.heart_rate_step = clamp(self.heart_rate_step, -variability * 2.0, variability * 2.0)

    sensor_quantization = self.random.gauss(0.0, variability * 0.08)
    return self.heart_rate_drift + self.heart_rate_step + sensor_quantization

  def noise_drift(self, value, dt, mean_reversion_seconds, step_stddev, limit):
    reversion = math.exp(-dt / mean_reversion_seconds)
    value = value * reversion
    value += self.random.gauss(0.0, step_stddev * math.sqrt(dt))
    return clamp(value, -limit, limit)


def create_default_profile(seed=None):
  return RiderProfile(DEFAULT_RIDER_PROFILE, seed=seed)
